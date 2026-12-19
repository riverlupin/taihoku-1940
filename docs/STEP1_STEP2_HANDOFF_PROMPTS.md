# 《臺北 1940》Step 1 & Step 2 交接指令集（參考卡茲克圓明園工作流）

這份文件整理了兩件事：
1. **為什麼《圓明園》大作不是「只靠 Blender 盲畫」**：拆解真正能做到 85–90 分寫實感的開源工具棧。
2. **可直接複製貼上給「本機 Antigravity」的 Step 1 與 Step 2 完整執行指令**，讓本機端自動串接 **Google Colab L4 GPU**。

---

## 一、 圓明園級工作流核心借鏡（数字生命卡兹克 · 2026-12）

真正拉開「樂高 PS1」與「電影／寫實 3A」差距的，不是單一軟體，而是這 **5 條工程紀律**：

1. **先史料與幾何比例，再雕刻，最後才貼圖與渲染**：蒐集數百份平面圖、立面照、航拍、修復報告，確定尺寸與柱距後才動手建細節。
2. **大量實例化（Instancing）與模組化重複構件**：不要複製 500 份獨立高模窗戶或斗拱；只精雕 1 組標準構件（窗框、拱心石、愛奧尼克柱頭、屋瓦），再重複實例化（實例化曾讓圓明園專案 RAM 從 `33GB` 降至 `2GB`）。
3. **漸進式算圖閘門（Progressive Rendering）**：
   - 第一輪：`Workbench` 灰模（960×540）只檢查輪廓、比例、透視與位置。
   - 第二輪：`EEVEE` 即時預覽檢查光影方向、玻璃反射、材質粗細對比。
   - 第三輪：**Colab L4 GPU `Cycles` + `AgX` 色彩管理**（1080p 24–64 adaptive samples，8 bounces，Albedo+Normal 去噪），烘焙成 **2K PBR 貼圖**（Albedo / Normal / Roughness / AO）再塞回網頁 `.glb`。
4. **多角色交叉審核（Cross-Review）**：建完一棟必須強制截四向正交圖 + 人眼視角 + 鳥瞰圖，與歷史照片併排抓破面、浮空與比例失調。
5. **自動清理與資源佇列**：每次渲染／烘焙完成自動刪除暫存 `.exr` 與多餘快取（避免硬碟爆量）。

---

## 二、 免費開源專業工具棧（完整推薦清單）

| 類別 | 工具名稱 | 用途（白話說明） | 費用 |
| :--- | :--- | :--- | :---: |
| **核心 3D 建模與算圖** | **Blender** (4.x+) | 建築主體精雕、倒角、布林開窗、UV 展開、Cycles 光線追蹤烘焙 | 免費開源 |
| **雲端 GPU 自動化** | **`google-colab-cli`** (`googlecolab/google-colab-cli`) | 讓本機 Antigravity 直接下指令開 Colab L4 GPU 跑腳本、抓回成果、自動關機（免手動上傳瀏覽器） | 開源（耗 Colab CU） |
| **AI 操作 Blender 橋樑** | **`blender-mcp`** | 讓 AI 直接讀寫 Blender 場景與執行 `bpy` 建模腳本、抓視窗截圖審核 | 免費開源 |
| **建築尺寸參數化** | **Bonsai（原 BlenderBIM）** | Blender 的專業建築外掛（IFC 標準），用來管理柱距、樓高、門窗尺寸表 | 免費開源 |
| **老照片反推相機與比例** | **fSpy** | 把老照片丟進去拉透視線，自動反推拍攝角度與焦距，再匯入 Blender 疊圖校準模型比例 | 免費開源 |
| **地圖與航拍對齊** | **QGIS** | 疊合 1940 臺北市街圖、美軍航拍與現代 GPS 座標，輸出精確建築紅線與街道夾角 | 免費開源 |
| **無縫 PBR 材質製作** | **Material Maker** | 用節點生成高細節紅磚、洗石子、十三溝面磚、銅綠屋頂與雨水髒漬法線貼圖 | 免費開源 |
| **網頁輕量化壓縮** | **`@gltf-transform/cli`** | 將 Blender 烘出的重 `.glb` 以 Draco／Meshopt 與 KTX2 壓縮，讓手機網頁載入飛快 | 免費開源 |
| **自動截圖驗收** | **Playwright** | 自動打開網頁拍指定視角與手機版畫面，確認無破圖與錯誤訊息 | 免費開源 |

### Colab L4 算力費用粗估（2026 參考價）
- **T4 GPU**：約 `1.19 CU / hr`（省錢，但 Cycles 烘焙較慢）
- **L4 GPU（22.5 GB VRAM，最推薦）**：約 `1.71 CU / hr`
- **A100 40GB**：約 `5.40 CU / hr`（只有一次烘整城 4K 超大貼圖才需要）
- **估計花費**：
  - 單棟 Tier S 旗艦建築（2K PBR 烘焙 + 4 角度高採樣驗收圖）：L4 約 **20–45 分鐘**（約 **`0.6 – 1.3 CU`**）
  - 3 棟 Tier S（監察院、總督府、大阪商船）全部完成：L4 約 **1.5–2.5 小時**（約 **`2.6 – 4.3 CU`**）

---

## 三、 本機一鍵初始化（先把工具裝好）

請在你的本機 Linux 終端機執行：
```bash
bash /path/to/setup_local_riverlupin_desktop.sh
```
（完整腳本已同步放在倉庫的 `scripts/setup_local_riverlupin_desktop.sh` 與 Google Drive 備份資料夾。）

---

## 四、 可直接複製貼上：Step 1 指令（史料蒐集、校正與規則建立）

> 在本機 Antigravity 打開 `taihoku-1940` 專案資料夾後，直接複製以下區塊貼上：

```text
你是《臺北 1940 · 臺北驛一公里圈》的首席歷史考證與 3D 技術美術。
請以「docs/RESEARCH_DOSSIER_v3.md」為最高準則，先執行 Step 1（嚴禁在無史料處憑空捏造建築細節）：

1. 針對 Tier S 三棟現存旗艦地標建立本機考證資料夾 `research/tier_s/`：
   - `prefectural_hall/`（監察院／臺北州廳）
   - `governor_general/`（臺灣總督府／總統府）
   - `osaka_shosen/`（大阪商船株式會社／國家攝影文化中心臺北館）
   請逐一蒐集並整理：
   - 東、南、西、北四向與轉角參考照片 URL 與本地縮圖清單（優先 Wikimedia Commons、國家文化資產網、國家文化記憶庫）
   - 真實建築平面長寬高、屋頂形式、窗戶開間數、柱式與外牆材質色票（紅磚／十三溝面磚／洗石子／銅綠）
   - 產出每棟的 `spec.json`（含尺寸、比例與必須雕刻的構件清單）與 `SOURCES.md`（標記來源與授權）

2. 針對 Tier A 具名地標建立 `research/tier_a/INDEX.md`，區分「現存」與「已拆除」，列出每棟已取得與尚缺的角度照片清單。

3. 檢查 `src/engine/spatialData.ts` 與 `src/engine/shophouseModular20.ts`：
   - 確保監察院、臺北市役所、三井物產、勸業銀行與臺北博物館前方街廓座標與 1940 史料圖一致
   - 確保中華路西側無臆測騎樓
   - 確保無史料街屋維持乾淨中性占位（Placeholder）

4. 跑一次自動化檢核：`npx tsx --test src/engine/spatialData.test.ts && npm run lint && npm run build` 與 XYZ 碰撞稽核，確認 `landmarkRoadAudit: []` 且沒有任何建築壓到馬路或人行道。

5. 完成後先不要直接開 GPU，回報我：
   - 3 棟 Tier S 的參考資料完整度（缺哪一面照片）
   - 若要進入 Step 2，預計每一棟要用 Blender + Colab L4 烘焙哪些構件與多少 CU。
```

---

## 五、 可直接複製貼上：Step 2 指令（Blender 精雕 + Colab L4 GPU Cycles 烘焙）

> 確認 Step 1 考證資料齊全後，在本機 Antigravity 貼上以下指令啟動自動化管線：

```text
現在進入 Step 2：以「卡茲克圓明園級工程紀律」升級《臺北 1940》三棟 Tier S 旗艦地標（監察院、臺灣總督府、大阪商船）及鐵路／號誌／行人系統。

嚴格遵守以下技術流程：
1. 【Blender 模組化精雕】
   - 先用 Python (`bpy`) 針對單一地標建立參數化腳本 `blender_scripts/build_<landmark>.py`
   - 必須做出真實立體倒角、凹陷窗洞、獨立窗框與平衡錘窗格、柱頭／山牆線腳、屋瓦與塔樓層次，嚴禁平滑方塊糊貼圖
   - 大量重複構件（窗框、拱心石、欄杆、面磚飾帶）必須使用 Instancing 實例化以節省記憶體

2. 【漸進式驗收閘門（先本地省錢，後上 GPU）】
   - Stage A（Workbench 灰模）：先渲染東／南／西／北＋鳥瞰＋人眼 6 張灰模圖，與 `research/tier_s/` 史料照片併排檢查輪廓比例
   - Stage B（比例鎖定後才上 Colab L4 GPU）：使用 `google-colab-cli` 執行 `colab run --gpu L4 blender_scripts/colab_bake_landmark.py`
     - 在 L4 上以 Blender Cycles + `AgX` 色彩管理執行高採樣渲染與 2K PBR 貼圖烘焙（Albedo、Normal、Roughness、AO，加上適度雨水垂流髒漬）
     - 自動下載成果至 `public/models/tier_s/<landmark>/` 並清理遠端暫存檔，確保執行完立刻釋放 GPU 不浪費 CU

3. 【網頁端最佳化與整合】
   - 使用 `@gltf-transform/cli` 對 `.glb` 執行壓縮與紋理最佳化（目標單棟壓縮後 <= 8MB，手機端維持流暢）
   - 在 `src/engine/` 替換對應之 Tier S 精模，確保陰影、夜間窗光與座標對齊道路無浮空、無穿幫

4. 【強制自我檢視與發布】
   - 執行測試、lint、build 與 XYZ 碰撞稽核
   - 用 Playwright 實測桌面與手機版（`390×844`），截圖驗證 3 棟 Tier S 近景與遠景
   - 回報實際花費的 Colab L4 時數與 CU、檔案大小、以及與舊版對比截圖，確認無誤後推送到 `main` 與 `gh-pages`。
```
