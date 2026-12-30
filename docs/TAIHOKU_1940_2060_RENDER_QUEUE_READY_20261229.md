# 2060 專用渲染佇列已通過｜2026-12-29
Gimo 授權專用監看（非 SSH、非系統服務、非常駐開機自啟）；臺北賓館 R10 真實母檔首次全自動收發測試成功。

**Antigravity 接下來每輪建模後，若該輪需視覺品質審視，直接呼叫下面的固定 Linux client，待結果存回同一地標的 gimo2060_receipts/<job_id>/，讀 PNG 與 receipt，再做下一輪缺陷修正。不要再讓 Gimo 手工搬檔。**

```bash
python3 /home/riverlupin/.local/share/taihoku2060/submit_2060.py '/home/riverlupin/桌面/taihoku-1940/outbox/v5_run/taipei_guest_house/taipei_guest_house_master.blend' --id guesthouse_R2_20261229_001 --view se_hero --samples 64 --wait-min 30
```
請將 blend 路徑改成實際 R2/R3/R4/R5 已另存且考證過的版本（不是反覆對同一母檔渲染），job ID 使用唯一的 ASCII 英數、底線或連字符。view 可選 south_front、se_hero 或 active，預設 720p，必要時加 --size 1080p。一次一件，不可同時啟動多人或多 GPU 工作；如 GPU 忙，Windows 會延後。逾時先查既有 ID，不要重送或覆寫原檔。Tailscale 或權限拒絕即停止回報，不改權限或另走其他帳號。

Windows 監看 17:31 起動，8 小時後自動收工，重開機不自啟。需要時 Gimo 手動開啟 F:\Taihoku1940_GPU_Worker\render_queue_v1\START_2060_WATCHER.cmd；停止用同資料夾 STOP_2060_WATCHER.cmd（讓當前一件完成）。只認證固定 manifest、可信自製 packed .blend，禁止執行傳入程式、無 CPU fallback、10 分鐘渲染上限。用同一固定鏡頭與 AgX 曝光做輪間比較。

## 已完成的自動測試
job_id: guesthouse_auto_R10_20261229_1732；source SHA256 d14deec6666c20f86e7e8d2dd56923122765d6ecbf876db0485882a00452f8f0；OPTIX / NVIDIA GeForce RTX 2060 / Blender 4.2.23 LTS；1280×720，64 samples，render_seconds 11.098，Windows 完整 worker 20.485秒。結果 SHA256 1632a7ac4ba5ed0c8e33bdeff861417b4efb3f15f4105a8f2a22242efd901d2f。實際輸出 `outbox/v5_run/taipei_guest_house/gimo2060_receipts/guesthouse_auto_R10_20261229_1732/render.png`。上一輪人工測試兩視角9.229、8.813秒。此檔12材質、0 packed images，沒有聲稱自動做出PBR貼圖；GPU回圖供AI診斷，烘焙另行驗收。

保持 v5.3 的史料考證、母檔保護及城市整合規範；此次只新增受控 GPU job 機制，不改主專案程式、Git或正式網站。用一棟比較每輪與以往最後才渲染的實際節省與改善，不為加輪數而加輪數。
