import React, { useEffect, useState } from 'react';
import { resolveAssetUrl } from '../engine/assetUrl';
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Columns2,
  Crosshair,
  GripVertical,
  Layers,
  SlidersHorizontal,
  X,
} from 'lucide-react';
import type { PhotoPortal } from '../engine/types';

type CompareMode = 'split' | 'side-by-side' | 'ghost';

interface PhotoPortalOverlayProps {
  portals: PhotoPortal[];
  activePortal: PhotoPortal;
  cameraUnlocked: boolean;
  onSelectPortal: (portal: PhotoPortal) => void;
  onRealignCamera: (portal: PhotoPortal) => void;
  onClose: () => void;
}

export const PhotoPortalOverlay: React.FC<PhotoPortalOverlayProps> = ({
  portals,
  activePortal,
  cameraUnlocked,
  onSelectPortal,
  onRealignCamera,
  onClose,
}) => {
  const [compareMode, setCompareMode] = useState<CompareMode>('split');
  const [splitPercent, setSplitPercent] = useState(50);
  const [opacityPercent, setOpacityPercent] = useState(86);
  const [isDraggingCurtain, setIsDraggingCurtain] = useState(false);
  const [mobileCollapsed, setMobileCollapsed] = useState(false);
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
  }, [activePortal.id]);

  // Safety cleanup in case window loses focus mid-gesture
  useEffect(() => {
    const clearDrag = () => setIsDraggingCurtain(false);
    window.addEventListener('blur', clearDrag);
    return () => window.removeEventListener('blur', clearDrag);
  }, []);

  const updateSplitFromClientX = (clientX: number) => {
    const w = Math.max(1, window.innerWidth);
    const pct = Math.max(4, Math.min(96, Math.round((clientX / w) * 100)));
    setSplitPercent(pct);
  };

  const currentIdx = portals.findIndex((p) => p.id === activePortal.id);
  const handleStep = (delta: number) => {
    setImgError(false);
    const safeIdx = currentIdx >= 0 ? currentIdx : 0;
    const nextIdx = (safeIdx + delta + portals.length) % portals.length;
    onSelectPortal(portals[nextIdx]);
  };

  const displayIdx = currentIdx >= 0 ? String(currentIdx + 1).padStart(2, '0') : '自選';
  const totalStr = String(portals.length).padStart(2, '0');

  return (
    <>
      {/* 1. SPLIT CURTAIN OR GHOST OVERLAY PLATE */}
      {compareMode !== 'side-by-side' && (
        <div
          className="fixed inset-0 z-10 pointer-events-none flex items-center justify-center"
          aria-label="歷史老照片光學比對層"
        >
          <div
            className="relative w-full h-full overflow-hidden"
            style={{
              clipPath:
                compareMode === 'split' ? `inset(0 ${100 - splitPercent}% 0 0)` : 'none',
              opacity:
                compareMode === 'ghost' ? opacityPercent / 100 : Math.max(0.45, opacityPercent / 100),
            }}
          >
            {!imgError ? (
              <img
                src={resolveAssetUrl(activePortal.imagePath)}
                alt={activePortal.title}
                referrerPolicy="no-referrer"
                onError={() => setImgError(true)}
                className={`w-full h-full ${
                  activePortal.isMapOverlay ? 'object-contain bg-[#161718]/75' : 'object-cover'
                } sepia-[0.14] contrast-[1.03]`}
              />
            ) : (
              <div className="w-full h-full flex items-center justify-center bg-[#18191b]/85 text-[#c8c0b4] text-sm">
                無法顯示典藏影像：{activePortal.title}
              </div>
            )}
          </div>

          {/* 44px Touch-Safe Pointer-Captured Curtain Divider Handle */}
          {compareMode === 'split' && (
            <div
              role="slider"
              aria-label="左右拖曳捲簾比對老照片與 3D 現場"
              aria-valuemin={4}
              aria-valuemax={96}
              aria-valuenow={splitPercent}
              data-testid="curtain-handle"
              className="curtain-touch-handle absolute top-0 bottom-0 w-11 -translate-x-1/2 pointer-events-auto cursor-ew-resize select-none flex items-center justify-center"
              style={{ left: `${splitPercent}%` }}
              onPointerDown={(e) => {
                e.preventDefault();
                e.stopPropagation();
                try {
                  e.currentTarget.setPointerCapture(e.pointerId);
                } catch {
                  // Ignore browsers/tests without pointer capture support
                }
                setIsDraggingCurtain(true);
                updateSplitFromClientX(e.clientX);
              }}
              onPointerMove={(e) => {
                if (!isDraggingCurtain) return;
                e.preventDefault();
                e.stopPropagation();
                updateSplitFromClientX(e.clientX);
              }}
              onPointerUp={(e) => {
                e.stopPropagation();
                setIsDraggingCurtain(false);
                try {
                  if (e.currentTarget.hasPointerCapture(e.pointerId)) {
                    e.currentTarget.releasePointerCapture(e.pointerId);
                  }
                } catch {
                  // ignore
                }
              }}
              onPointerCancel={() => setIsDraggingCurtain(false)}
              onLostPointerCapture={() => setIsDraggingCurtain(false)}
              title="左右拖曳捲簾比對老照片與 3D 現場"
            >
              <div className="absolute top-0 bottom-0 left-1/2 -translate-x-1/2 w-0.5 bg-[#f3efe6]/90 pointer-events-none" />
              <div className="relative z-10 w-9 h-12 rounded-full bg-[#161719]/92 border border-[#f3efe6]/70 shadow-xl flex items-center justify-center text-[#f3efe6] hover:bg-[#2a2d32]">
                <GripVertical className="w-4 h-4" />
              </div>
            </div>
          )}
        </div>
      )}

      {/* 2. SLIM MOBILE-ONLY TOP ACTION BAR (Exit / Realign / Collapse always reachable!) */}
      <div
        className="md:hidden fixed top-2.5 inset-x-2.5 z-30 flex items-center justify-between gap-2 px-2.5 py-1.5 bg-[#161719]/95 border border-[#ede9df]/18 rounded-lg shadow-xl pointer-events-auto"
        aria-label="手機版古今對照快捷列"
      >
        <div className="min-w-0 flex-1">
          <div className="text-[10px] text-[#b4ab9c] font-mono-tabular truncate">
            {displayIdx}/{totalStr} · {activePortal.year}
          </div>
          <div className="text-[11px] font-semibold text-[#f3efe6] truncate">
            {activePortal.title}
          </div>
        </div>
        <button
          type="button"
          onClick={() => onRealignCamera(activePortal)}
          aria-label="重對角度"
          className={`inline-flex items-center gap-1 px-2 py-1 text-[10px] font-medium rounded whitespace-nowrap shrink-0 ${
            cameraUnlocked
              ? 'bg-[#8b3a2e] text-[#f5f1e8]'
              : 'bg-[#26292e] text-[#d6cfc2]'
          }`}
        >
          <Crosshair className="w-3 h-3" />
          對角
        </button>
        <button
          type="button"
          onClick={() => setMobileCollapsed((v) => !v)}
          aria-expanded={!mobileCollapsed}
          aria-label={mobileCollapsed ? '展開控制面板' : '收合控制面板'}
          className="inline-flex items-center gap-0.5 px-2 py-1 text-[10px] text-[#ede9df] bg-[#24272c] border border-[#ede9df]/14 rounded whitespace-nowrap shrink-0"
        >
          {mobileCollapsed ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          {mobileCollapsed ? '展開' : '收合'}
        </button>
        <button
          type="button"
          onClick={onClose}
          aria-label="關閉歷史影像比對"
          className="p-1 text-[#d5cfc4] hover:text-[#f3efe6] bg-[#24272c] rounded shrink-0"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* 3. SIDE-BY-SIDE LIVE REFERENCE PANEL (clean top band on mobile, left card on desktop) */}
      {compareMode === 'side-by-side' && (
        <div
          className="fixed left-2.5 right-2.5 top-[58px] md:left-5 md:right-auto md:top-24 z-20 md:w-[min(460px,44vw)] bg-[#161719]/94 border border-[#ede9df]/18 rounded-lg overflow-hidden shadow-2xl pointer-events-auto"
          aria-label="老照片並排對照檢視窗"
        >
          <div className="px-2.5 py-1 md:px-3 md:py-1.5 bg-[#1d1f23] border-b border-[#ede9df]/12 flex items-center justify-between text-[10px] md:text-[11px] text-[#d6cfc2]">
            <span className="truncate">{activePortal.year} 歷史原照（下方／右側可旋轉 3D）</span>
            <span className="font-mono-tabular text-[#9c9487] shrink-0 ml-2">LIVE 3D ⇄</span>
          </div>
          <div className="relative w-full h-[25vh] md:h-auto md:aspect-[4/3] bg-[#121315] flex items-center justify-center overflow-hidden">
            {!imgError ? (
              <img
                src={resolveAssetUrl(activePortal.imagePath)}
                alt={activePortal.title}
                referrerPolicy="no-referrer"
                onError={() => setImgError(true)}
                className="w-full h-full object-contain"
              />
            ) : (
              <span className="text-xs text-[#a9a194]">影像載入失敗</span>
            )}
          </div>
        </div>
      )}

      {/* 4. COLLAPSED MOBILE MINI-BAR (leaves >88% of phone screen clear for 3D & curtain dragging!) */}
      {mobileCollapsed && (
        <div className="md:hidden fixed bottom-2.5 left-1/2 -translate-x-1/2 z-30 flex items-center gap-1.5 px-2.5 py-1.5 bg-[#161719]/94 border border-[#ede9df]/18 rounded-full shadow-xl pointer-events-auto">
          <button
            type="button"
            onClick={() => handleStep(-1)}
            aria-label="上一張"
            className="p-1.5 text-[#ede9df] bg-[#222427] rounded-full"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => setMobileCollapsed(false)}
            className="px-2.5 py-1 text-[11px] text-[#f3efe6] whitespace-nowrap"
          >
            展開控制 ({compareMode === 'split' ? `${splitPercent}%` : compareMode === 'ghost' ? '疊合' : '並排'})
          </button>
          <button
            type="button"
            onClick={() => handleStep(1)}
            aria-label="下一張"
            className="p-1.5 text-[#ede9df] bg-[#222427] rounded-full"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* 5. ARCHIVAL PORTAL INSPECTOR CARD (top-right on desktop, compact bottom sheet on mobile) */}
      <aside
        className={`fixed z-30 bg-[#161719]/96 border border-[#ede9df]/16 rounded-lg text-[#ede9df] shadow-2xl pointer-events-auto ${
          mobileCollapsed ? 'hidden md:block' : 'block'
        } max-md:inset-x-2.5 max-md:bottom-2.5 max-md:top-auto max-md:max-h-[38vh] max-md:overflow-y-auto max-md:p-2.5 md:top-5 md:right-5 md:w-[356px] md:p-3.5`}
        aria-label="歷史影像光學對照控制台"
      >
        {/* Desktop Header (mobile uses slim top bar above) */}
        <div className="hidden md:flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="text-[11px] text-[#b4ab9c] font-mono-tabular">
              典藏影像 {displayIdx} / {totalStr} · {activePortal.year}
            </div>
            <h2 className="font-serif-editorial text-sm font-semibold text-[#f3efe6] leading-snug mt-0.5">
              {activePortal.title}
            </h2>
            <p className="text-[11px] text-[#a9a194] mt-0.5 truncate">{activePortal.location}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="關閉歷史影像比對"
            className="p-1.5 text-[#b4ab9c] hover:text-[#f3efe6] rounded transition-colors shrink-0"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Direct Jump Selector across ALL 25 Local Archival Photos */}
        <div className="md:mt-2.5">
          <label className="sr-only" htmlFor="photo-portal-select">
            快速切換歷史老照片
          </label>
          <select
            id="photo-portal-select"
            value={currentIdx >= 0 ? activePortal.id : ''}
            onChange={(e) => {
              const found = portals.find((p) => p.id === e.target.value);
              if (found) onSelectPortal(found);
            }}
            className="w-full px-2.5 py-1.5 text-xs bg-[#212327] text-[#f0ebe1] border border-[#ede9df]/15 rounded focus:outline-none focus:border-[#c9b998]"
          >
            {currentIdx < 0 && <option value="">{activePortal.title}</option>}
            {portals.map((p, idx) => (
              <option key={p.id} value={p.id}>
                {String(idx + 1).padStart(2, '0')}. {p.title} ({p.year})
              </option>
            ))}
          </select>
        </div>

        {/* 3 Comparison Modes: Split Curtain / Side-by-Side / Ghost Overlay */}
        <div className="mt-2 md:mt-2.5 grid grid-cols-3 gap-1.5" role="group" aria-label="對照顯示模式">
          <button
            type="button"
            onClick={() => setCompareMode('split')}
            className={`inline-flex items-center justify-center gap-1 px-2 py-1.5 text-[11px] font-medium rounded border transition-colors ${
              compareMode === 'split'
                ? 'bg-[#d5cfc4] text-[#141618] border-[#d5cfc4]'
                : 'bg-[#212327] text-[#cfc8bb] border-[#ede9df]/12 hover:bg-[#2a2d33]'
            }`}
          >
            <SlidersHorizontal className="w-3 h-3" />
            捲簾比對
          </button>
          <button
            type="button"
            onClick={() => setCompareMode('side-by-side')}
            className={`inline-flex items-center justify-center gap-1 px-2 py-1.5 text-[11px] font-medium rounded border transition-colors ${
              compareMode === 'side-by-side'
                ? 'bg-[#d5cfc4] text-[#141618] border-[#d5cfc4]'
                : 'bg-[#212327] text-[#cfc8bb] border-[#ede9df]/12 hover:bg-[#2a2d33]'
            }`}
          >
            <Columns2 className="w-3 h-3" />
            並排環視
          </button>
          <button
            type="button"
            onClick={() => setCompareMode('ghost')}
            className={`inline-flex items-center justify-center gap-1 px-2 py-1.5 text-[11px] font-medium rounded border transition-colors ${
              compareMode === 'ghost'
                ? 'bg-[#d5cfc4] text-[#141618] border-[#d5cfc4]'
                : 'bg-[#212327] text-[#cfc8bb] border-[#ede9df]/12 hover:bg-[#2a2d33]'
            }`}
          >
            <Layers className="w-3 h-3" />
            透明疊合
          </button>
        </div>

        <p className="hidden md:block text-[11px] text-[#d1cabd] leading-relaxed mt-2.5">
          {activePortal.description}
        </p>

        {/* Optical Sliders */}
        {compareMode !== 'side-by-side' && (
          <div className="mt-2 pt-2 md:mt-2.5 md:pt-2.5 border-t border-[#ede9df]/10 space-y-1.5 md:space-y-2">
            {compareMode === 'split' && (
              <label className="block">
                <div className="flex items-center justify-between text-[10px] md:text-[11px] text-[#c7bfb2] mb-1">
                  <span>捲簾位置（可拖曳畫面中線）</span>
                  <span className="font-mono-tabular" data-testid="split-percent-readout">{splitPercent}%</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={splitPercent}
                  onChange={(e) => setSplitPercent(Number(e.target.value))}
                  aria-label="捲簾比對比例"
                  className="w-full archival-slider"
                />
              </label>
            )}
            <label className="block">
              <div className="flex items-center justify-between text-[10px] md:text-[11px] text-[#c7bfb2] mb-1">
                <span>老照片透明度</span>
                <span className="font-mono-tabular">{opacityPercent}%</span>
              </div>
              <input
                type="range"
                min={10}
                max={100}
                value={opacityPercent}
                onChange={(e) => setOpacityPercent(Number(e.target.value))}
                aria-label="光學疊合透明度"
                className="w-full archival-slider"
              />
            </label>
          </div>
        )}

        {/* Prev/Next & Camera Re-align Controls */}
        <div className="mt-2 pt-2 md:mt-3 md:pt-2.5 border-t border-[#ede9df]/10 flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => handleStep(-1)}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs bg-[#222427] hover:bg-[#2c2f33] text-[#ede9df] rounded transition-colors whitespace-nowrap shrink-0"
            >
              <ChevronLeft className="w-3.5 h-3.5" />
              上一張
            </button>
            <button
              type="button"
              onClick={() => handleStep(1)}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs bg-[#222427] hover:bg-[#2c2f33] text-[#ede9df] rounded transition-colors whitespace-nowrap shrink-0"
            >
              下一張
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
          <button
            type="button"
            onClick={() => onRealignCamera(activePortal)}
            className={`inline-flex items-center gap-1 px-2.5 py-1.5 text-[11px] font-medium rounded transition-colors whitespace-nowrap shrink-0 ${
              cameraUnlocked
                ? 'bg-[#8b3a2e] text-[#f5f1e8] hover:bg-[#a14537]'
                : 'bg-[#26292e] text-[#cfc8bb] hover:bg-[#32363c]'
            }`}
            title="將 3D 攝影機重新對齊至老照片拍攝角度"
          >
            <Crosshair className="w-3.5 h-3.5" />
            重對角度
          </button>
        </div>
      </aside>
    </>
  );
};
