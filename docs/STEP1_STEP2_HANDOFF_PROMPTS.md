# 《臺北 1940》全自動本機安裝 ＋ Google Colab GPU 一鍵啟動指南

所有腳本（**Blender 3 棟 Tier S 精雕烘焙器**、**Colab 遠端驅動器**、**本機全自動安裝＋啟動器**）都已寫好並通過實測，你現在只需要 **貼一行指令** 就能全部自動完成。

---

## 一、 最省力：一行指令全自動安裝＋直接啟動 Colab GPU

### 選項 A（推薦先跑 1 棟試水溫：大阪商船，約 0.4–0.8 CU）
```bash
curl -fsSL https://raw.githubusercontent.com/riverlupin/taihoku-1940/main/scripts/setup_local_riverlupin_desktop.sh | bash -s -- --run-colab osaka_shosen --gpu L4
```

### 選項 B（安裝後一次烘焙全部 3 棟 Tier S：大阪商船 + 監察院 + 臺灣總督府，約 1.5–3.0 CU）
```bash
curl -fsSL https://raw.githubusercontent.com/riverlupin/taihoku-1940/main/scripts/setup_local_riverlupin_desktop.sh | bash -s -- --run-colab all --gpu L4
```

### 選項 C（只裝好環境與本機 0 CU 自我測試，暫時不動用 Colab CU）
```bash
curl -fsSL https://raw.githubusercontent.com/riverlupin/taihoku-1940/main/scripts/setup_local_riverlupin_desktop.sh | bash
```

> **誠實說明唯一需要你點一下的地方**：第一次執行 `google-colab-cli` 時，終端機會顯示一個 Google 授權網址，需要你在瀏覽器點一次「允許」並貼回授權碼；之後會自動記住登入狀態，**全程免手動開瀏覽器 Colab、免上傳 Notebook、跑完自動關機止血 CU**。

---

## 二、 你貼下指令後，系統會自動幫你做完這 7 件事

1. 自動偵測你的中文／英文桌面（`~/桌面` 或 `~/Desktop`），同步最新專案到 **`桌面/taihoku-1940/`**。
2. 自動安裝網頁依賴（`npm install`）、**`@gltf-transform/cli`**（3D 模型網頁壓縮）與 **Playwright Chromium**。
3. 自動安裝 **`uv`**、官方 **`google-colab-cli`** 與 **`agy` Colab 插件**。
4. 若本機沒有 Blender 4.x，自動免 `sudo` 下載並安裝 **Blender 4.2 LTS** 到 `~/.local/opt/blender-4.2`。
5. 自動掛載 **`mcp-for-blender`** 外掛，讓本機 Antigravity 也能直接操控 Blender。
6. 把兩份文件與一鍵啟動器 **`桌面/啟動_臺北1940_Colab烘焙.sh`** 放到你的桌面。
7. 跑一次本機 0 CU 自我測試；若加了 `--run-colab`，接著立刻：
   - 開啟 Colab **`L4`** GPU（若額度不足會明確提示改用 `--gpu T4`）
   - 上傳 `scripts/blender_tier_s_builder.py` 並在 Colab 上安裝 Blender 4.2 LTS
   - 以 **Cycles GPU + AgX 色彩管理** 執行高採樣渲染（3 張驗證圖）＋ 2K PBR 烘焙（Albedo / Roughness / Normal / AO / ORM）＋ `.glb` 匯出
   - 自動打包下載回 `outbox/colab_tier_s/`、壓縮網頁版至 `public/models/tier_s/<landmark>.glb`
   - **不論成功或中斷，自動觸發 `EXIT trap` 關閉 Colab VM**，確保不會忘記關機燒掉 CU。

---

## 三、 之後隨時單獨重跑 Colab 的指令

```bash
# 單棟試跑（推薦 L4）
bash ~/桌面/啟動_臺北1940_Colab烘焙.sh osaka_shosen L4

# 改跑監察院或臺灣總督府
bash ~/桌面/啟動_臺北1940_Colab烘焙.sh prefectural_hall L4
bash ~/桌面/啟動_臺北1940_Colab烘焙.sh governor_general L4

# 3 棟一次跑完（若沒有 L4 配額可把 L4 改為 T4）
bash ~/桌面/啟動_臺北1940_Colab烘焙.sh all L4
```

---

## 四、 給本機 Antigravity 接手用的完整指令（直接複製貼上）

當上面裝好、打開本機 Antigravity 載入 `~/桌面/taihoku-1940` 後，直接貼這段：

```text
我已經跑完 setup_local_riverlupin_desktop.sh，專案裡的 scripts/blender_tier_s_builder.py、scripts/colab_remote_driver.py 與 scripts/run_colab_tier_s.sh 都已經就緒。
請直接幫我執行以下全自動流程（不要重造輪子）：

1. 檢查 colab usage 與目前的 public/models/tier_s/ 檔案；若尚未跑完 osaka_shosen、prefectural_hall、governor_general，請直接執行：
   bash scripts/run_colab_tier_s.sh --landmark all --gpu L4 --resolution 2048 --samples 48
   （若 L4 額度不足自動改用 --gpu T4）。
2. 確認下載回來的 renders/*.png、baked_pbr/* 與 public/models/tier_s/*.glb 都存在且檔案正常，並打開 renders/*.png 幫我檢查建築比例、圓頂/塔樓、窗框與光影。
3. 依據 docs/RESEARCH_DOSSIER_v3.md 的史料要求，開始補強三棟 Tier S 旗艦建築的精細度（窗花、欄杆、柱頭、雨水髒漬與修復實測色彩），每改一輪先跑本機 --stage workbench 檢查，確認比例正確再上 Colab L4 --stage cycles_bake。
4. 把確認驗收的 GLB 整合回 src/engine/，跑完 npx tsx --test src/engine/spatialData.test.ts、npm run lint、npm run build 與 XYZ 碰撞稽核後再部署至 GitHub Pages。
```

---

## 五、 圓明園級免費開源工具棧對照

| 工具 | 角色 | 是否已自動安裝 |
| :--- | :--- | :---: |
| **Blender 4.2 LTS** | 建築硬表面精雕、倒角、UV、Cycles GPU AgX 烘焙 | 是（本機 + Colab 皆自動） |
| **`google-colab-cli`** | 終端機自動開關 Colab GPU、上傳執行下載 | 是 |
| **`mcp-for-blender`** | 讓 AI 直接讀寫 Blender 場景 | 是（外掛已整合） |
| **`@gltf-transform/cli`** | 網頁端 GLB/WebP/Meshopt 壓縮 | 是 |
| **Playwright** | 自動截圖驗證桌面與手機版畫面 | 是 |
| **QGIS** | 1940 街圖、美軍航拍與現代 GPS 對位 | 選裝（加 `--with-apt`） |
| **fSpy / Material Maker / Bonsai** | 老照片反推透視 / PBR 節點 / 建築尺寸參數 | 選裝 |
