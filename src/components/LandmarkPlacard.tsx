import React, { useState, useEffect } from 'react';
import { Camera, Compass, X } from 'lucide-react';
import { resolveAssetUrl } from '../engine/assetUrl';
import { getPhotoPortalForLandmark } from '../engine/spatialData';
import type { LandmarkRecord, PhotoPortal } from '../engine/types';

interface LandmarkPlacardProps {
  landmark: LandmarkRecord;
  onFocusLandmark: (id: string) => void;
  onCompareOldPhoto: (portal: PhotoPortal) => void;
  onClose: () => void;
}

export const LandmarkPlacard: React.FC<LandmarkPlacardProps> = ({
  landmark,
  onFocusLandmark,
  onCompareOldPhoto,
  onClose,
}) => {
  const [imgFailed, setImgFailed] = useState(false);

  useEffect(() => {
    setImgFailed(false);
  }, [landmark.id]);

  const matchingPortal = getPhotoPortalForLandmark(landmark);

  return (
    <aside
      className="fixed left-3 right-3 bottom-14 md:left-5 md:right-auto md:bottom-28 md:w-[348px] max-h-[62vh] md:max-h-[78vh] overflow-y-auto z-30 bg-[#161719]/95 border border-[#ede9df]/15 rounded-lg text-[#ede9df] shadow-2xl pointer-events-auto"
      aria-label="地標建築史考證銘牌"
    >
      {landmark.archivePhoto && !imgFailed && (
        <button
          type="button"
          onClick={() => matchingPortal && onCompareOldPhoto(matchingPortal)}
          className="group relative block h-36 w-full bg-[#1d1f22] overflow-hidden border-b border-[#ede9df]/10 text-left cursor-pointer"
          title="點擊立即以老照片對照現場 3D 視角"
        >
          <img
            src={resolveAssetUrl(landmark.archivePhoto)}
            alt={landmark.archiveCaption || landmark.name1940}
            referrerPolicy="no-referrer"
            onError={() => setImgFailed(true)}
            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
          />
          {matchingPortal && (
            <span className="absolute top-2 right-2 inline-flex items-center gap-1 px-2 py-1 text-[10px] font-medium bg-[#141618]/88 text-[#f3efe6] border border-[#ede9df]/25 rounded">
              <Camera className="w-3 h-3 text-[#d5cfc4]" />
              點擊對照現場角度
            </span>
          )}
          <div className="absolute inset-x-0 bottom-0 px-3 py-1.5 bg-gradient-to-t from-black/85 via-black/45 to-transparent text-[10px] text-[#dfd8cb] leading-tight">
            {landmark.archiveCaption}
          </div>
        </button>
      )}

      <div className="p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="text-[11px] text-[#b4ab9c] font-mono-tabular">
              {landmark.lod} · 距原點 {landmark.distanceM.toFixed(1)} m · {landmark.choName} ({landmark.choRomaji})
            </div>
            <h3 className="font-serif-editorial text-base font-semibold text-[#f3efe6] mt-0.5 leading-snug">
              {landmark.name1940}
            </h3>
            <div className="text-xs text-[#a9a194] mt-0.5">
              現代對照：{landmark.nameModern}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="關閉地標考證銘牌"
            className="p-1 text-[#b4ab9c] hover:text-[#f3efe6] rounded transition-colors shrink-0"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <p className="text-xs text-[#d6cfc2] leading-relaxed mt-2.5">
          {landmark.description}
        </p>

        <dl className="mt-3 pt-2.5 border-t border-[#ede9df]/10 space-y-1.5 text-[11px]">
          <div className="flex gap-2">
            <dt className="text-[#948c80] shrink-0 w-14">竣工／設計</dt>
            <dd className="text-[#dfd8cb]">{landmark.builtYear} · {landmark.architect}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="text-[#948c80] shrink-0 w-14">構造考證</dt>
            <dd className="text-[#dfd8cb]">{landmark.verifiedSpecs}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="text-[#948c80] shrink-0 w-14">右手座標</dt>
            <dd className="text-[#dfd8cb] font-mono-tabular">
              X {landmark.x >= 0 ? `+${landmark.x.toFixed(1)}` : landmark.x.toFixed(1)} m / Z {landmark.z >= 0 ? `+${landmark.z.toFixed(1)}` : landmark.z.toFixed(1)} m
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="text-[#948c80] shrink-0 w-14">回溯來源</dt>
            <dd className="text-[#b4ab9c] leading-snug break-words min-w-0">{landmark.verificationSource}</dd>
          </div>
        </dl>

        <div className="mt-3 pt-2.5 border-t border-[#ede9df]/10 flex items-center justify-end gap-2">
          {matchingPortal && (
            <button
              type="button"
              onClick={() => onCompareOldPhoto(matchingPortal)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-[#8b3a2e] text-[#f5f1e8] hover:bg-[#a14537] rounded transition-colors whitespace-nowrap shrink-0"
            >
              <Camera className="w-3.5 h-3.5" />
              老照片對照現場角度
            </button>
          )}
          <button
            type="button"
            onClick={() => onFocusLandmark(landmark.id)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-[#d5cfc4] text-[#141618] hover:bg-[#ebe6dc] rounded transition-colors whitespace-nowrap shrink-0"
          >
            <Compass className="w-3.5 h-3.5" />
            飛往視角
          </button>
        </div>
      </div>
    </aside>
  );
};
