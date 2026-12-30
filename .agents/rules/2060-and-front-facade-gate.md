---
trigger: always_on
description: 臺北1940鐵則：RTX 2060 GPU算圖管線優先規則＋建築正面最高權重與零幻想／零偏移加重扣分規範
---

# 鐵則：RTX 2060 GPU 算圖管線優先 × 建築正面最高權重與零幻想／零偏移加重扣分

## 鐵則 A：GimoCenter RTX 2060 OptiX 算圖管線優先規範
1. 本機 Linux（Intel HD 620）無獨顯，**凡進入視覺檢視算圖（尤其 `1920×1080`），一律優先使用 `/home/riverlupin/.local/share/taihoku2060/submit_2060.py`**（Taildrop → `gimocenter` RTX 2060 OptiX，單張 1080p 約 22–45 秒）。
2. 標準格式：
   ```bash
   python3 /home/riverlupin/.local/share/taihoku2060/submit_2060.py '<packed.blend>' --id <唯一ASCII_ID> --view active --size 1080p --samples 48 --wait-min 10
   ```
   送件前 `.blend` 必位於 `/home/riverlupin/桌面/taihoku-1940/` 內、執行 `pack_all()` 打包貼圖、並切好 `scene.camera`；一次只送一件。
3. 回傳必驗 `gimo2060_receipts/<job_id>/receipt.json`：`status == "complete"`、`backend == "OPTIX"`、`"RTX 2060" in device` 與輸出 `render.png` SHA256 吻合。
4. **止血規則**：遇 `TimeoutError`（常見原因：Windows 端 `F:\Taihoku1940_GPU_Worker\render_queue_v1\START_2060_WATCHER.cmd` 滿 8 小時自動收工）或 Tailscale 阻斷時，**立刻停止回報使用者**；嚴禁重送同一 job ID、嚴禁繞過權限、**未經同意嚴禁退回本機 CPU 硬跑或開 Colab 燒 CU**。

## 鐵則 B：建築「正面」最高權重、零幻想、零偏移加重扣分規範
1. **最高權重**：建築**正面（主立面）**必須投入最多建模與檢查心力，正面驗收佔總分 **50%**，正面不及格整棟直接不及格。
2. **建模前必寫《正面元素座標對軸清單》**：對照晴天正面實照＋原始立面圖，列出主牆寬高比、收邊材質與脊頭數量端點、門窗／拱洞數量與拱弧高寬比及垂直對軸、所有裝飾的真實外觀與座標；實照沒有的**嚴禁腦補**。
3. **加重扣分制（自動否決門檻 `< 90`）**：
   - **幻想裝飾（實照沒有卻自編）**：每項 **重扣 15 分**。
   - **偏移／錯位／比例失真（對軸歪斜、遮擋、走樣）**：每項 **重扣 10 分**。
   - 出現任 1 項幻想裝飾或位移錯誤，該輪自評即**不得超過 85 分（強制不通過）**，嚴禁進 `.glb` 烘焙。
4. **R3 與 R6 逐項稽核（含 300% 局部特寫強制驗收）**：
   - 正立面平視圖**與關鍵局部 300% 放大特寫（高塔／車寄／山牆／拱廊欄杆／整體高寬比）**必與晴天實照、歷史原貌照 1:1 並排，逐項勾稽並老實扣分。
   - **禁止以「網頁 MB 預算」當作偷懶簡化幾何的藉口**：嚴禁拿任意檔案大小上限（例如 `<= 10.5 MB`）合理化方塊柱頭、光禿山牆、方棍欄杆或未經同意對主體做 `DECIMATE` 破壞精雕；誠實檢討不得避重就輕、不得把未修的粗糙處包裝成「為了優化而精簡」。
