# 《臺北 1940 · 臺北驛一公里圈》專案狀態與 2.0 驗證報告 (`PROJECT_STATUS.md`)

> **最後更新時間**：2026-12-19（v2.0 全面升級與兩輪視覺自檢完成）  
> **檢核環境**：Antigravity 雲端 Linux 沙盒（Ubuntu 24.04 / 2 vCPU / 7.8 GB RAM / **無實體獨立顯示卡**）、Node.js v22、Three.js `0.187.0`、**Headless Blender `4.0.2`**、Google Chrome / Playwright SwiftShader WebGL。  
> **來源基準**：自 Google Drive 復原之 1.0 壓縮檔 [`taihoku_1940_antigravity_src.zip`](https://drive.google.com/file/d/1eb8QgR_5hd3ynHNPAou5wtORoZ934J0z/view)（14.5 MB）升級產出 2.0。

---

## 一、1.0 → 2.0 幾何與資產實測對比

| 指標 | 1.0 校正後實測 | **2.0 最終實測 (`xyz_audit_v2.json`)** | 說明 |
| :--- | :---: | :---: | :--- |
| **一般網格數 (`standardMeshes`)** | 2,590 | **3,795** | 地標精細結構補強（鐵道飯店、監察院、大阪商船、公會堂、市役所） |
| **實例化網格群組 (`instancedMeshes`)** | 41 組（20,114 實例） | **76 組（32,466 實例）** | 導入 5 套街區差異化街屋原型、後落增建與 16 直式＋12 橫式歷史招牌 |
| **總三角形面數 (`totalTriangles`)** | 739,910 tris | **1,242,464 tris** | 以 InstancedMesh 批次繪製承載街屋增量，壓低 Draw Call 增長 |
| **總頂點數 (`totalVertices`)** | 1,444,745 verts | **2,807,178 verts** | 含拱廊、馬薩斜頂、窗框、女兒牆與裝飾帶立體細節 |
| **缺 UV 網格 (`meshesMissingUV`)** | 0 | **0** | 100% 覆蓋 |
| **隱藏互動 Hitbox (`hiddenHitboxCount`)** | 37 | **37** | 全數對齊 `LandmarkRegistry` |
| **匯出 `.glb` 模型檔（本機驗證）** | `65.33 MB` (`taihoku_1940_calibrated.glb`) | **`110.96 MB` (`taihoku_1940_v2_calibrated.glb`)** | `assets_3d/` 已加入 `.gitignore`，未打包進原始碼壓縮包 |
| **街屋壓路 / 壓人行道碰撞** | 0 / 0 | **0 / 0** | 涵蓋 **1,134 棟沿街街屋**（250+194+329+63+298）＋ **536 棟後落**（195+170+171）＋ **841 棟宿舍** |
| **核心地標異常 (`landmarkRoadAudit`)** | 0 | **0（空陣列）** | 含修正第二輪抓出之鐵道飯店灌木下沉 `-0.205m` |
| **巴士路點偏離車道 (`busWaypointOffRoadAudit`)** | 0 | **0（空陣列）** | 100% 吸附於路網中心線 |

> ⚠️ **離線貼圖與 GPU 說明**：原專案執行期透過 Canvas / Web Worker 動態生成材質（`photoTextureStitcher.ts`、`pbrWorker.ts`），無頭匯出 `.glb` 時不會將瀏覽器動態 Canvas 貼圖序列化進檔案。本沙盒無實體獨立顯示卡，未執行 Cycles OptiX/CUDA 烘焙；`colab_gpu_worker.ipynb` 與 `scripts/colab_bake_and_render.py` 維持為**已備妥、尚未在 Colab GPU 執行**的腳本工具。

---

## 二、2.0 五大核心升級摘要

1. **核心地標基準拉齊與歷史考據重製**（對齊第三代臺北驛精度基準）：
   - **鐵道飯店 (`Taiwan_Railway_Hotel`)**：重製為 `buildTaiwanRailwayHotel20`（`src/engine/districts/phase3ZhongxiaoPortal.ts`），還原紅白橫帶四根門柱與三球路燈、鍛鐵大門、半圓迴車道、三幢曼薩爾板岩斜屋頂與屋脊鐵飾、老虎窗、小塔樓、北翼二樓外廊、紅白條紋煙囪與 3D 隅石／拱心石。
   - **監察院／臺北州廳 (`Taihoku_Prefectural_Hall`)**：重製（`src/engine/districts/phase5EastAndFabric.ts`），校正約 25.2m 氧化銅扁圓頂＋12 扇橢圓牛眼窗、平頂車寄、紅白環帶雙塔與南翼外角塔、雙層柱廊與曼薩爾屋頂。
   - **大阪商船株式會社 (`Osaka_Shosen_Taipei`)**：移除模糊歪斜老照片裁切貼圖，改以清晰 512px 北投窯業十三溝面磚（`photoTextureStitcher.ts`）重建，45° 轉角挑出陽台、興亞式山牆與凹曲線深綠琉璃瓦塔樓面向東北（`+X, -Z`）。
   - **臺北市役所 (`Taihoku_City_Hall_1940`)** 與 **臺北公會堂 (`Taihoku_Public_Hall`)**：更新國防色十三溝面磚、雙橫紋巨柱、挑空三拱門廊、6 扇摩爾式窗、6 扇圓形氣窗與菱形徽飾。
2. **模組化街屋系統與街區空間收緊**：
   - 新增 [`src/engine/shophouseModular20.ts`](./src/engine/shophouseModular20.ts)，實作 5 大街區原型（榮町銀座、本町辰野紅磚、表町現代主義、京町早期牌樓、建成町後驛批發），採 6.8–8.2m 狹長街面、16.5–20.5m 縱深、差異化樓層／亭仔腳／屋頂與 16 直式＋12 橫式日治招牌。
   - 收緊次要街道人行道外擴（`3.2m → 1.8m`，`roadNetwork.ts`），補入建成町商圈、砂礫內庭墊與 536 棟後落增建，消除原本大片不合理的空地草皮。
3. **手機版「古今對照」緊急修復**：
   - 修復 `PhotoPortalOverlay.tsx`、`MuseumHUD.tsx`、`LandmarkPlacard.tsx` 與 `src/index.css`：導入 44px 指標捕獲拖曳把手（`setPointerCapture`）、手機端自動隱藏背景 Header 與 Dock、預設收合控制列、底部抽屜可折疊，以及手機端上下不重疊的並排環視模式。
   - 將預設年代從 `1938` 調整為 `1940`，開啟老照片對照時自動同步對應年代（避免 1940-1948 三代站照片背後顯示二代站）。
4. **擴充架構預留（30–50+ 棟高精度地標）**：
   - 新增 [`src/engine/landmarkRegistry.ts`](./src/engine/landmarkRegistry.ts)，已註冊 37 處地標；支援以 `loadGlbOverride()` 延遲載入並原地替換外部 Blender `.glb` 精模（保留 Raycast Hitbox 與視角錨點），以及 1 Hz 距離分級細節裁切（`updateDistanceCulling()`）。
5. **多輪自我檢視（Self-Audit）已修復問題**：
   - 修正 `createArchedWallGeo` 拱門置中與公尺比例 UV（`archGeometry.ts`）。
   - 修正街屋亭仔腳拱廊縮放與 `kawaraRoofInst` 深度（`shophouseModular20.ts`）。
   - 提亮 ACES Filmic 下過暗的北投土黃溝面磚與國防色十三溝面磚（`photoTextureStitcher.ts`）。
   - 調整大阪商船老照片對位視角避開棕櫚樹、壓低塔樓屋瓦反光、修正鐵道飯店灌木下沉至地面以上並補拱心石（`phase3ZhongxiaoPortal.ts`、`spatialData.ts`）。
   - 挖空臺北公會堂三拱門廊內部陰影空間（`landmarksOuter.ts`）。
   - 對齊市役所二樓外廊水平腰線與欄杆至最外側第 4 根柱子（`landmarksCore.ts`）。
   - 將街屋屋頂上方 `sillBeltInst` 白色整面蓋板縮回臨街女兒牆前緣，還原鳥瞰視角下深灰混凝土與黑瓦屋頂質感（`shophouseModular20.ts`）。

---

## 三、2.0 最終自動化與視覺驗證結果

- [x] `npx tsx --test src/engine/spatialData.test.ts` → **11 / 11 通過**
- [x] `npm run lint` (`tsc --noEmit`) → **0 錯誤**
- [x] `npm run build` → **1.89s 建置成功**（僅含既有單一 JS chunk 超過 500 kB 的打包提示）
- [x] `npx tsx scripts/audit_xyz_and_export_glb.ts` → **0 筆道路／人行道碰撞、0 筆地標異常、0 筆公車路點偏離、GLB 匯出 `110.96 MB`**
- [x] Playwright Headless Chrome WebGL 視覺複檢（桌面＋手機 `390×844` 共 15 張截圖）→ **`console_errors: []`**、手機捲簾拖曳實測 **`50% → 26%`**、無版面重疊／遮擋／破面。
- [ ] ⚠️ **本沙盒無獨立顯卡**：`colab_gpu_worker.ipynb` 與外部高解析度 PBR 貼圖烘焙尚未於 GPU 環境執行。
- [ ] **後續階段保留**：完整桌面／平板／手機 UI/UX 改版與多建築擴充介面，依約留待 2.0 上線後討論。
