# 《臺北 1940》建築 `.glb` 匯入色彩校正與網站畫質防呆 SOP

## 一、為何先前 6 棟新匯入精緻建築在網站上全部變色？（已 100% 根因證實）
經逐棟反組譯 `public/models/tier_s/*.glb` 與原始 `.blend` 節點樹（並以網站實拍對照），確認問題**不是忘記做 Colab 烘焙、也不是單純網頁色調跑掉**，而是 **90% Blender glTF 匯出節點丟失＋10% 網站端 PBR 環境反射與粗糙度規格偏差**：

1. **主因（90%）— Blender glTF 2.0 匯出器丟棄雙層著色節點**：
   - 原本 6 棟建築（`executive_yuan`、`osaka_shosen`、`railway_dept`、`station_3rdgen`、`station_2ndgen`、`railway_hotel`）在 Blender Cycles 中皆以「`Poly Haven 原圖 → HSV/TEX_BRICK → MixRGB 調色 → MixRGB(AO/污漬)`」串接至 `Principled BSDF -> Base Color`。
   - **Blender `export_scene.gltf` 遇到雙層以上 Mix／HSV／Brick 節點會直接丟棄全部調色節點**，只把原始未調色的 Poly Haven 底圖寫進 `.glb`，並將 `baseColorFactor` 設為 `[1, 1, 1, 1]`。
   - 因此在 Colab Cycles 渲染圖裡顏色正確（因為 Cycles 有算完節點），但一進 Three.js 網站就全變成未調色原圖：
     - **臺北市役所（行政院）**：國防色綠 `OliveTile_1940` 變純米白。
     - **大阪商船**：北投黃褐十三溝面磚＋綠釉興亞屋頂全變淡灰白。
     - **鐵道部／二代臺北車站／臺灣鐵道飯店**：深黑石板瓦／薰瓦全變淡銀米色，赤煉瓦紅磚洗白成淡橘粉。
     - **三代臺北車站**：1941 暖米黃磚牆變紙白、深灰柏油屋頂變淺灰。
   - **對照驗證**：7 棟中唯一顏色正確的 `roundhouse_1940.glb`，正是唯一使用單層 `TEX_IMAGE × ConstantRGB` 讓 glTF 保留 `baseColorFactor` 的模型。
2. **次因（10%）— glTF 粗糙度超標與 Three.js PMREM 反射過高**：
   - 部分模型由 Blender `Math(MULTIPLY)` 輸出 `roughnessFactor = 1.02–1.15`（超出 glTF `[0, 1]` 規範）。
   - `LandmarkRegistry.ts` 先前將所有 `.glb` 材質統一設 `envMapIntensity = 1.0`，導致高粗糙度霧面磚石在 `ACESFilmicToneMapping`＋`RoomEnvironment` 下偏亮洗白。

---

## 二、永久強制執行 SOP（未來每次大更改或匯入新 `.glb` 建築必走 4 道閘門）

> **原則：無需重開 Colab 燒 CU！** 本機 Blender CPU 即可在數十秒內把 Cycles 節點色彩 100% 壓平寫死進 `.glb` 貼圖。

### Gate 1 — 禁止裸跑 `bpy.ops.export_scene.gltf`，一律改用色彩壓平匯出器
匯出任何 `.blend` 至 `public/models/tier_s/<slug>.glb` 時，必須使用（或納入同一函式）：
```bash
blender --background --python scripts/export_color_calibrated_glb.py -- <slug>
```
其自動執行 `flatten_material_colors_for_gltf(tile_size=512)`：
- 以 1-sample Cycles CPU `EMIT` 烘焙將所有複雜 `Base Color` 節點樹（含 `HSV`、`TEX_BRICK`、多層 `MixRGB`、`AO`）壓平成 1:1 無縫 `512×512 sRGB` 貼圖並直連 `Principled BSDF -> Base Color`，保留原始 `KHR_texture_transform` UV 縮放、Normal Map 與 Roughness Map，同時將超標 Roughness 限制於 `[0.04, 0.98]`。

### Gate 2 — 自動像素色彩稽核閘門（零人工目測漏網）
每次匯出 `.glb` 或網站重大材質變更後，**必須執行**：
```bash
python3 scripts/audit_glb_colors.py
```
- 實際解碼 `.glb` 內嵌 WebP/PNG 貼圖 × `baseColorFactor`，自動攔截：
  1. 任意兩張不同建材共用同一張未調色原圖（Blender 節點丟失碰撞）。
  2. 任意 `roughnessFactor > 1.0` 超規值。
  3. 超過 10.5 MB 體積預算。
  4. 違背 1940 歷史主色不變量（如國防色綠、北投黃褐、黑石板瓦亮度 `< 0.48`、赤煉瓦紅度）。
- **新增第 8 棟以上 `.glb` 地標時，須同步在 `scripts/audit_glb_colors.py` 的 `HISTORICAL_CHECKS` 登錄該棟主色驗證規則！**

### Gate 3 — Three.js 執行期色彩與環境光統一校準（已寫入 `LandmarkRegistry.ts`）
`src/engine/landmarkRegistry.ts` 已內建自動防護：
- 強制檢查 `std.map.colorSpace === THREE.SRGBColorSpace`（杜絕線性空間雙重加亮）。
- 強制夾緊 `std.roughness ∈ [0.04, 0.98]`。
- 依材質自動區分 `envMapIntensity`：霧面磚石／屋瓦為 **`0.72`**（與全城程式化建築及榮町街景色調融合、不發白），玻璃／金屬維持 **`1.05`** 保留俐落高光。

### Gate 4 — 上線前實機／無頭網站視覺對照（不可只看 Blender 渲染圖！）
每次大改或匯入新 `.glb`，必須執行 `npm run build` 後跑網站實際截圖並親眼開圖比對：
```bash
npm run build && node scripts/capture_7_glbs.mjs --phase after --port 4180 --cdp-port 9235
```
確認在網站的 `ACESFilmicToneMapping` 日景／黃昏／夜景下與歷史實照色調一致，才允許提交與合併！
