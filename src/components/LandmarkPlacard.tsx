import React from 'react';
import { Compass, X } from 'lucide-react';
import type { LandmarkRecord } from '../engine/types';

interface LandmarkPlacardProps {
  landmark: LandmarkRecord;
  onFocusLandmark: (id: string) => void;
  onClose: () => void;
}

export const LandmarkPlacard: React.FC<LandmarkPlacardProps> = ({
  landmark,
  onFocusLandmark,
  onClose,
}) => {
  return (
    <aside
      data-testid="landmark-placard"
      className="fixed z-30 w-[264px] max-w-[78vw] max-h-[calc(100dvh-24px)] overflow-y-auto rounded-xl bg-[#141618]/88 border border-[#ede9df]/16 text-[#ede9df] shadow-2xl backdrop-blur-md pointer-events-auto p-3.5"
      style={{
        top: 'max(10px, env(safe-area-inset-top))',
        right: 'max(10px, env(safe-area-inset-right))',
      }}
      aria-label="1940 地標考證資訊"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-[10px] text-[#b4ab9c] font-mono-tabular">
            {landmark.choName} · {landmark.builtYear}
          </div>
          <h3 className="font-serif-editorial text-sm font-semibold text-[#f3efe6] mt-0.5 leading-snug">
            {landmark.name1940}
          </h3>
          <div className="text-[11px] text-[#a9a194] mt-0.5">{landmark.architect}</div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="關閉地標資訊"
          className="p-1 text-[#b4ab9c] hover:text-white rounded transition-colors shrink-0"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <p className="text-[11px] text-[#d6cfc2] leading-relaxed mt-2">{landmark.description}</p>

      <div className="mt-2.5 pt-2 border-t border-white/10 flex items-center justify-end gap-2">
        <button
          type="button"
          onClick={() => onFocusLandmark(landmark.id)}
          className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium bg-[#d5cfc4] text-[#141618] hover:bg-[#ebe6dc] rounded transition-colors whitespace-nowrap"
        >
          <Compass className="w-3 h-3" />
          飛往近看
        </button>
      </div>
    </aside>
  );
};
