import React, { useEffect, useState } from 'react';
import {
  Compass,
  MapPin,
  Menu,
  Moon,
  RotateCcw,
  Smartphone,
  Sun,
  Sunset,
  X,
} from 'lucide-react';
import {
  CAMERA_BOOKMARKS,
  ERA_CONFIGS,
  LANDMARKS,
} from '../engine/spatialData';
import type {
  EraId,
  LandmarkRecord,
  LightingMode,
  OverlayState,
} from '../engine/types';

interface MinimalLeftRailProps {
  era: EraId;
  lighting: LightingMode;
  activeBookmark: string;
  overlays: OverlayState;
  zoomFactor: number;
  onEraChange: (era: EraId) => void;
  onLightingChange: (mode: LightingMode) => void;
  onBookmarkSelect: (id: string) => void;
  onOverlaysChange: (next: OverlayState) => void;
  onSelectLandmarkFromDirectory: (landmark: LandmarkRecord) => void;
  onResetZoom: () => void;
}

export const MinimalLeftRail: React.FC<MinimalLeftRailProps> = React.memo(({
  era,
  lighting,
  activeBookmark,
  overlays,
  zoomFactor,
  onEraChange,
  onLightingChange,
  onBookmarkSelect,
  onOverlaysChange,
  onSelectLandmarkFromDirectory,
  onResetZoom,
}) => {
  const [open, setOpen] = useState(false);
  const [landmarksExpanded, setLandmarksExpanded] = useState(false);
  const [portraitHintDismissed, setPortraitHintDismissed] = useState(false);
  const [isPortraitMobile, setIsPortraitMobile] = useState(false);

  useEffect(() => {
    const check = () => {
      const w = window.innerWidth;
      const h = window.innerHeight;
      setIsPortraitMobile(h > w && w < 820);
    };
    check();
    window.addEventListener('resize', check);
    window.addEventListener('orientationchange', check);
    return () => {
      window.removeEventListener('resize', check);
      window.removeEventListener('orientationchange', check);
    };
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === 'Escape') setOpen(false);
      if (e.key === 'm' || e.key === 'M') setOpen((v) => !v);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const eraList: EraId[] = ['1938', '1940', '1945'];

  return (
    <>
      {/* Gentle Dismissible Landscape Hint (only shown on narrow portrait screens) */}
      {isPortraitMobile && !portraitHintDismissed && (
        <div
          className="fixed top-2.5 left-1/2 -translate-x-1/2 z-30 flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#141618]/78 border border-[#ede9df]/18 text-[11px] text-[#ede9df]/90 backdrop-blur-sm shadow-lg whitespace-nowrap"
          role="status"
        >
          <Smartphone className="w-3.5 h-3.5 rotate-90 text-[#d5cfc4] shrink-0" />
          <span>建議橫放裝置探索</span>
          <button
            type="button"
            onClick={() => setPortraitHintDismissed(true)}
            aria-label="關閉橫放提示"
            className="ml-0.5 p-0.5 text-[#a9a194] hover:text-white"
          >
            <X className="w-3 h-3" />
          </button>
        </div>
      )}

      {/* Ultra-Small Collapsed Left Trigger Button (default state: almost invisible on screen) */}
      {!open && (
        <button
          type="button"
          data-testid="left-rail-toggle"
          onClick={() => setOpen(true)}
          aria-label="開啟探索選單"
          aria-expanded={false}
          className="fixed z-30 flex items-center justify-center w-9 h-9 rounded-lg bg-[#141618]/48 hover:bg-[#141618]/80 border border-white/15 text-[#ede9df]/85 hover:text-white backdrop-blur-sm transition-colors shadow"
          style={{
            top: 'max(10px, env(safe-area-inset-top))',
            left: 'max(10px, env(safe-area-inset-left))',
          }}
        >
          <Menu className="w-4 h-4" />
        </button>
      )}

      {/* Compact Left Drawer (only appears when explicitly tapped) */}
      {open && (
        <aside
          data-testid="left-rail-drawer"
          aria-label="臺北 1940 精簡導覽選單"
          className="fixed z-40 w-[224px] max-w-[78vw] max-h-[calc(100dvh-20px)] overflow-y-auto rounded-xl bg-[#141618]/92 border border-[#ede9df]/15 text-[#ede9df] shadow-2xl backdrop-blur-md p-2.5 space-y-2.5"
          style={{
            top: 'max(10px, env(safe-area-inset-top))',
            left: 'max(10px, env(safe-area-inset-left))',
          }}
        >
          {/* Minimal Header */}
          <div className="flex items-center justify-between border-b border-white/10 pb-2">
            <div>
              <h1 className="font-serif-editorial text-sm font-bold tracking-wide text-[#f3efe6] leading-tight">
                臺北 1940
              </h1>
              <div className="text-[10px] text-[#a9a194]">{ERA_CONFIGS[era].yearTag}</div>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="收合選單"
              className="p-1 rounded hover:bg-white/10 text-[#b4ab9c] hover:text-white transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Quick Viewpoints */}
          <div>
            <div className="flex items-center gap-1 text-[10px] text-[#a9a194] mb-1.5">
              <Compass className="w-3 h-3" />
              <span>快速視角</span>
            </div>
            <div className="grid grid-cols-2 gap-1">
              {CAMERA_BOOKMARKS.map((bm) => {
                const active = activeBookmark === bm.id;
                return (
                  <button
                    key={bm.id}
                    type="button"
                    onClick={() => {
                      onBookmarkSelect(bm.id);
                      setOpen(false);
                    }}
                    className={`px-2 py-1.5 text-[11px] rounded text-left truncate transition-colors ${
                      active
                        ? 'bg-[#d5cfc4] text-[#141618] font-medium'
                        : 'bg-white/[0.05] text-[#d6cfc2] hover:bg-white/[0.12]'
                    }`}
                  >
                    {bm.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Era Switcher */}
          <div>
            <div className="text-[10px] text-[#a9a194] mb-1.5">年份</div>
            <div className="grid grid-cols-3 gap-1">
              {eraList.map((id) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => onEraChange(id)}
                  className={`px-1.5 py-1 text-[11px] rounded transition-colors ${
                    era === id
                      ? 'bg-[#8a3e32] text-[#f5f1ea] font-medium'
                      : 'bg-white/[0.05] text-[#b9b1a4] hover:text-white'
                  }`}
                >
                  {id}
                </button>
              ))}
            </div>
          </div>

          {/* Lighting Switcher */}
          <div>
            <div className="text-[10px] text-[#a9a194] mb-1.5">天光</div>
            <div className="grid grid-cols-3 gap-1">
              {(
                [
                  { id: 'day', label: '日景', Icon: Sun },
                  { id: 'dusk', label: '黃昏', Icon: Sunset },
                  { id: 'night', label: '夜景', Icon: Moon },
                ] as const
              ).map(({ id, label, Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => onLightingChange(id)}
                  className={`inline-flex items-center justify-center gap-1 px-1.5 py-1 text-[11px] rounded transition-colors ${
                    lighting === id
                      ? 'bg-[#2e3338] text-[#f3efe6] border border-white/25'
                      : 'bg-white/[0.05] text-[#b4ab9c] hover:text-white border border-transparent'
                  }`}
                >
                  <Icon className="w-3 h-3" />
                  {label}
                </button>
              ))}
            </div>
          </div>

          {/* Pure 1940 Labels + Zoom Reset (zero modern comparison UI!) */}
          <div className="flex items-center gap-1.5 pt-1 border-t border-white/10">
            <button
              type="button"
              aria-pressed={overlays.showCho1940}
              onClick={() =>
                onOverlaysChange({
                  showCho1940: !overlays.showCho1940,
                  showModernRoads: false,
                  showLodRings: false,
                })
              }
              className={`flex-1 px-2 py-1.5 text-[11px] rounded border transition-colors ${
                overlays.showCho1940
                  ? 'bg-[#2a2e2c] border-[#8db0a6]/50 text-[#dce8e4]'
                  : 'border-white/12 text-[#b4ab9c] hover:text-white'
              }`}
            >
              1940 町名
            </button>
            <button
              type="button"
              onClick={onResetZoom}
              className="inline-flex items-center gap-1 px-2 py-1.5 text-[11px] rounded border border-white/12 text-[#b4ab9c] hover:text-white transition-colors font-mono-tabular"
              title="重設焦距為 1.0×"
            >
              <RotateCcw className="w-3 h-3" />
              {zoomFactor.toFixed(1)}×
            </button>
          </div>

          {/* Collapsible Landmark Quick Jump */}
          <div className="border-t border-white/10 pt-2">
            <button
              type="button"
              onClick={() => setLandmarksExpanded((v) => !v)}
              className="w-full flex items-center justify-between text-[11px] text-[#d6cfc2] hover:text-white py-0.5"
            >
              <span className="inline-flex items-center gap-1">
                <MapPin className="w-3 h-3 text-[#c9b998]" />
                飛往地標 ({LANDMARKS.length})
              </span>
              <span className="text-[10px] text-[#9b9387]">{landmarksExpanded ? '收起' : '展開'}</span>
            </button>
            {landmarksExpanded && (
              <ul className="mt-1.5 max-h-[160px] overflow-y-auto space-y-0.5 pr-0.5">
                {LANDMARKS.map((lm) => (
                  <li key={lm.id}>
                    <button
                      type="button"
                      onClick={() => {
                        onSelectLandmarkFromDirectory(lm);
                        setOpen(false);
                      }}
                      className="w-full text-left px-2 py-1 rounded hover:bg-white/10 text-[11px] text-[#ede9df] truncate transition-colors"
                    >
                      {lm.name1940}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Minimal Dual-Stick Control Reference */}
          <div className="border-t border-white/10 pt-2 text-[10px] text-[#9b9387] leading-relaxed space-y-0.5">
            <div>左圓：↑前進 ↓後退 ←往上 →往下</div>
            <div>右圓：↑抬頭 ↓低頭 ←左轉 →右轉</div>
            <div>雙圓張開／合攏：放大／縮小</div>
          </div>
        </aside>
      )}
    </>
  );
});
