# Taihoku 1940（臺北 1940）專案核心鐵則

本專案所有工作階段必須嚴格遵守以下不可違背原則（詳細規範見 [IRON_RULE_VISUAL_REVIEW_AND_GDRIVE_DELIVERY.md](docs/IRON_RULE_VISUAL_REVIEW_AND_GDRIVE_DELIVERY.md) 與 [.agents/rules/visual-review-gdrive-delivery.md](.agents/rules/visual-review-gdrive-delivery.md)）：

1. **禁止自動推送 `gh-pages`**：本地僅在 `main` 分支作業，嚴禁擅自 push `gh-pages` 或更動遠端設定。
2. **解析度與驗收閘門**：所有模型驗收渲染一律使用 **1080p (`1920×1080`)**；第 3 輪與第 6 輪必須將模型與實照／原圖做同角度比對自檢。形狀與顏色達 **90 分以上**且經使用者確認後，才能進入 `.glb` UV 烘焙。
3. **資源與成本紀律**：未經核可不得消耗 Colab CU（預設 `0 Colab CU`）；本機 Blender 低負載執行：`OMP_NUM_THREADS=2 nice -n 19 ionice -c3 blender --background --threads 2 ...`。
4. **史實純淨**：統一日本時代稱謂（如臺北公會堂、1940 臺北市徽），嚴禁戰後字樣、國旗與戰後增建體量。
5. **視覺驗收雙軌強制交付（對話內嵌 ＋ Google Drive 同步上傳）**：
   - 凡屬**階段輸出品、比較升級輸出品、改善修復輸出品、方法改變／實驗之作、最終成品**，必須同時：
     - 複製關鍵合圖至 Artifact 目錄並在對話中用 `![說明](/絕對路徑)` 呈現；
     - 透過 bare `gdrive` 自動上傳至 `1940台北 / 99_階段驗收與比較暫存_專案完成後可整包刪除 / <編號>_<日治名>_<版本>_驗收後可刪/`（Folder ID：`1VmzwTt78keUd1rUixmJ18y2Y4iogwIJp`，嚴禁 `--type anyone` 公開分享），並在對話**最上方**提供可點擊的 Drive 連結。
   - 必須附帶「**最大進步前後對照圖**」、終版「**一張最佳代表實照對照總表**」，以及含**版本差異、優點、實耗時間與成本、客觀自我批評**的 `00_必先看_檢視順序與誠實檢討報告.txt/.md`。
   - 重大進展需要遠端轉看 3D 模型時，依序提供方案 A（360° MP4）、方案 B（未烘焙預覽 `.glb` ＋ 單檔 HTML）、方案 C（經確認之暫時唯讀通道，嚴禁碰 `gh-pages`）。
6. **RTX 2060 GPU 算圖管線優先（嚴禁自作主張燒 CPU）**：詳細見 [IRON_RULE_2060_PIPELINE_AND_FRONT_FACADE_GATE.md](docs/IRON_RULE_2060_PIPELINE_AND_FRONT_FACADE_GATE.md) 與 [.agents/rules/2060-and-front-facade-gate.md](.agents/rules/2060-and-front-facade-gate.md)。
   - 凡需視覺檢視算圖（尤其 1080p），一律優先呼叫 `/home/riverlupin/.local/share/taihoku2060/submit_2060.py`（Taildrop → `gimocenter` RTX 2060 OptiX，一次一件，必驗 `receipt.json`）。
   - 若逾時（如 Windows 監看 8 小時收工）或權限阻斷，**立刻停下回報使用者**；嚴禁重送舊 ID、嚴禁繞過權限、**未經同意嚴禁退回本機 CPU 硬跑或開 Colab 燒 CU**。
7. **建築正面最高權重 × 零幻想／零偏移加重扣分**：
   - 正面佔總分 **50%**，建模前必寫《正面元素座標對軸清單》（逐項核對晴天正面實照與立面原圖）。
   - **幻想裝飾（實照沒有卻自編）每項 -15 分**；**偏移／錯位／比例失真每項 -10 分**；任 1 項違規該輪自評即**不得超過 85 分（強制不通過，嚴禁烘焙）**。
