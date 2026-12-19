# 階段三：Antigravity 雲端沙盒 ↔ Google Colab GPU 橋接操作手冊

> **技術邊界誠實聲明（Honesty Gate）**：
> - 目前 Antigravity 雲端沙盒僅配備 **2 vCPU / 7.8 GB RAM，無實體獨立顯示卡（無 CUDA/OptiX）**，且**無法**直接從終端機繞過瀏覽器登入啟動您的 Google Colab 執行階段。
> - 本方案已完成所有腳本與 Notebook 撰寫，且 `scripts/colab_bake_and_render.py` 已在沙盒 Headless Blender 4.0.2 下通過 `--dry-run` 語法與管線實測；**實際的 CUDA/OptiX GPU 烘焙與高採樣算圖，需由您在 Google Colab 瀏覽器視窗開啟 `colab_gpu_worker.ipynb` 並點擊執行（尚未實跑消耗 CU）**。

---

## 橋接架構圖

```text
[Antigravity 雲端沙盒 (CPU)]                    [Google Drive 同步橋]                     [Google Colab (L4 / T4 GPU)]
  1. 寫入 bpy 優化腳本 / 校正 XYZ                  taihoku_1940_gpu_bridge/                 1. 掛載 Drive 讀取 .blend & 腳本
  2. 匯出 taihoku_1940_calibrated.blend   ───►     ├── colab_gpu_worker.ipynb      ───►     2. 安裝官方 Blender 4.2 LTS (CUDA/OptiX)
  3. 透過 gdrive CLI 推入 trigger_job.json          ├── taihoku_1940_calibrated.blend        3. 先跑 Pilot 試烘焙 + 視覺驗圖 (0 CU 浪費)
                                                   ├── colab_bake_and_render.py             4. 確認後全批次 2K PBR 烘焙 & 高採樣渲染
  5. gdrive 輪詢 job_result.json          ◄───     ├── trigger_job.json            ◄───     5. (選配) ComfyUI 增強貼圖並寫回 outbox/
  6. 拉回 baked_pbr/*.png 整合回 Three.js          └── outbox/ (PNG + job_result.json)
```

---

## 具體操作指令（在 Antigravity 雲端沙盒直接執行）

### 步驟 1：在 Google Drive 建立同步橋接資料夾（一次性）
```bash
# 查看既有專案資料夾 ID（您目前的 1940 專案位於資料夾 1aogK_hEoEBgfbEDQ52dKUWlsA_yGk-4Q）
gdrive readonly ls --max 20

# 於雲端硬碟根目錄建立專用同步資料夾（會印出新資料夾的 DRIVE_BRIDGE_FOLDER_ID）
gdrive mutate mkdir "taihoku_1940_gpu_bridge"
```

### 步驟 2：一鍵推送校正後 `.blend`、烘焙腳本、Colab Notebook 與 `trigger_job.json`
```bash
chmod +x scripts/sync_colab_bridge.sh
./scripts/sync_colab_bridge.sh push <DRIVE_BRIDGE_FOLDER_ID>
```
> 該指令會自動以 `application/vnd.google.colaboratory` MIME Type 上傳 `colab_gpu_worker.ipynb`，讓您在 Google Drive 雙擊即可直接於 Colab 開啟。

### 步驟 3：在 Google Colab 啟動 GPU 工作站
1. 在瀏覽器開啟剛上傳的 `colab_gpu_worker.ipynb`。
2. 點擊 `Runtime → Change runtime type → L4 GPU`（或 `T4 GPU`）。
3. 依序執行 **Cell 1 ~ Cell 4**（Pilot 試拍 1024px / 32 samples），肉眼檢視兩張驗證算圖（正北俯瞰圖＋站前廣場透視圖）。
4. 確認光影、法線與座標無誤後，將 Cell 5 的 `RUN_FULL_BATCH` 勾選為 `True` 執行正式 2K PBR 烘焙；若想讓 Antigravity 後續免手動再按執行，可開啟 **Cell 7 Watchdog 模式**（每 30 秒自動監聽新的 `trigger_job.json`）。

### 步驟 4：從 Antigravity 監控進度並拉回產出
```bash
# 檢查 Drive 橋接目錄與 job_result.json 是否產出
./scripts/sync_colab_bridge.sh status <DRIVE_BRIDGE_FOLDER_ID>

# 查看 outbox 完整檔案樹（含所有烘焙 PNG 的 FILE_ID）
./scripts/sync_colab_bridge.sh pull <DRIVE_BRIDGE_FOLDER_ID>

# 下載指定的 job_result.json 或烘焙完成之 PBR 貼圖
gdrive readonly download <RESULT_FILE_ID> --out assets_3d/colab_outbox/job_result.json
```

### 進階自動化監控（結合 Antigravity `/schedule`）
若您希望在 Colab 跑長批次算圖時自動追蹤完成狀態，可在聊天視窗使用 `/schedule` 設定排程任務，例如：
> 「每 15 分鐘幫我執行 `./scripts/sync_colab_bridge.sh status <DRIVE_BRIDGE_FOLDER_ID>`，只要偵測到 `job_result.json` 狀態為 `completed` 就下載驗圖並通知我。」
