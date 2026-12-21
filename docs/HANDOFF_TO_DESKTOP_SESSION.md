# 交接與同步清單 → `Taihoku 1940 Desktop Setup` Session（`/home/riverlupin/桌面/taihoku-1940`）

> **交接緣由**：使用者於 2026-12-20〜21 期間在雲端沙盒對話中完成了重大策略修訂、程式碼補齊與規範確立；為避免跨 Session 失聯，本文件將**所有最新結論、修正後方法論、新增程式碼與桌面檢查步驟**完整移交給本機正確的工作 Session（`Taihoku 1940 Desktop Setup`）。

---

## 一、 本機桌面 `/home/riverlupin/桌面/taihoku-1940` 同步與自檢指令

請在 `Taihoku 1940 Desktop Setup` Session 內於 `/home/riverlupin/桌面/taihoku-1940` 執行（或讓該 Session 直接執行並回報結果）：

```bash
cd /home/riverlupin/桌面/taihoku-1940
git fetch origin
git status -s
git pull --ff-only origin main
git log -n 5 --oneline

# 驗證核心檔案與新腳本是否全數到位
ls -la docs/MASTER_PLAN_v4_CLASSIFICATION_AND_METHODOLOGY.md \
       docs/HANDOFF_TO_DESKTOP_SESSION.md \
       scripts/fetch_tier_s_references.py \
       scripts/fetch_polyhaven_pbr.py \
       scripts/colab_hunyuan3d_ornaments.py \
       scripts/run_colab_ornaments.sh \
       scripts/blender_tier_s_builder.py \
       public/models/tier_s/manifest.json \
       research/tier_s/SOURCES.md

# 驗證網站測試與編譯（應顯示 36 棟地標、11/11 通過）
npx tsc --noEmit && npx tsx --test src/engine/spatialData.test.ts

# 驗證本機工具鏈（Blender / colab CLI / PBR 貼圖快取）
which blender colab node uv || true
blender --version | head -n 2 || true
ls -d assets_pbr/polyhaven/* 2>/dev/null || echo "PBR 尚未下載，需時執行：python3 scripts/fetch_polyhaven_pbr.py --res 2k"
```

---

## 二、 必須同步的認知核心（給 `Taihoku 1940 Desktop Setup` 閱讀確認）

請先完整讀取本倉庫中的 `docs/MASTER_PLAN_v4_CLASSIFICATION_AND_METHODOLOGY.md`，並確認與使用者對齊以下 **6 項不可違背的共識**：

1. **強制工作個性（`strict-anti-exaggeration-sop`）**：
   - 禁止遺漏任何一條使用者提示、數字或名單調整。
   - 禁止討好誇大（做不到直說、缺工具直說、有瑕疵自曝）。
   - 嚴格考量本機模型為 **Neon**（非 Carbon、非 Astra 6.3）與 **Token 消耗**，必須靠更齊全的結構化史料來補模型差距；海量搜集工作交低成本 Flash 處理。
2. **暫停烘焙與盲目建模（修模但不烘焙）**：
   - 參照卡茲克海晏堂 `haiyanA33.blend` 視窗純模型狀態：S 級先專心把幾何修到定位，**暫不開 Colab 燒 CU 做 Cycles 烘焙**。
3. **36 棟新分類（`臺北市尹官舍` 已自地圖與程式正式移除）**：
   - **S 級候選（15 棟）**：限「現況還在＋古蹟修復完成」；其中**臺灣總督府（總統府）不降級但放 S 後段**（須先核對大門變化、頂樓原材質／顏色〔現為綠色鐵皮〕、二戰轟炸前後差異）。
   - **A 級候選（19 棟）**：含被降級的 6 棟（**遞信部〔原色未知〕、臺大醫院舊館〔僅第一進完整、其餘規模大難確認〕、三井物產舊廈、臺北郵局、立法院／二高女、菊元百貨〔尚未修回／改建中〕**）＋ 9 棟戰後存續才消失 ＋ 4 棟二戰前／1945 消失（含使用者特別重視的**臺北州知事官邸**）。
   - **另行歸類（2 項）**：`京町改正街屋` → 四條街道考證；`臺北新公園` → 園區景觀類。
4. **兩大修正後的考證鐵律**：
   - **全生命週期時間軸**：從**確切消失年份一路往前推到「建築建立／落成時間」**！呈現年代是 1940 年代，**不代表 1910s–1930s 建立落成期資料不能用**；戰後存續建築更要找**戰後真實彩色底片**，再與落成期黑白照／《臺灣建築會誌》交叉比對，剔除戰後改色、加蓋樓層與現代招牌。
   - **消失建築（A 級）純考證方法論不可混入修復報告**：已消失建築不會有「變身公路局」、不會有「文資審議會議」、不會有「古蹟修復報告」，必須只用「建立〜1940〜消失前史料（30+ 份多角度照、會誌、公文類纂、戰後彩照、研究與模型）」獨立完成推論。
5. **資料門檻（30–50 份＋過目閘門）**：
   - 之前抓的 9 張照片遠遠不夠。S 最優先級必須湊齊 **30–50 份以上**高解析資料（四面立面齊全＋清晰屋頂空照＋盡量具備施工平面／立面／材質《臺灣建築會誌》或公文類纂），且**必須交使用者過目確認**；A 級同樣需 30 份以上多角度與文獻史料。
6. **下一個驗證練習（不急著全開施工）**：
   - 先用 **大阪商船株式會社臺北支店** 跑三階段盲測校準：
     - **Stage 1（純消失建築模擬）**：嚴格禁用公路局、文資會議、修復報告與修復後彩照，只用純 A 級方法論（1937 落成照＋《臺灣建築會誌》＋戰前史料＋方位查核）完成推論規格與自評分數。
     - **Stage 2（現存未修復額外軌測試）**：另行檢視公路局（2006 拉皮四層）與文資會議／修復報告補了哪些盲區。
     - **Stage 3（開獎比對）**：揭曉 30–50 份修復後實景照與專家爭議點，驗收 Stage 1 盲測分數，驗證通過再將 SOP 套用到全體 A 級建築。
   - 另開一個**低成本 Flash 獨立 Session** 專攻四條古街（京町／榮町／本町／表町）的 **1922 前舊街名**（西門街、北門街、撫臺前街、府直街、府前街、府後街、石坊街等）與魚夫／論壇資料定位。
