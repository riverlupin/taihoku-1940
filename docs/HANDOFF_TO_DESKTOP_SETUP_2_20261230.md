# 《臺北 1940》交接文件：Taihoku 1940 Desktop Setup-2

- **建立時間**：2026-12-30 06:30 (+08:00)
- **前序 Session**：`Taihoku 1940 Desktop Setup` (`bd0b5dc5-ba27-4d4d-afd8-402dd1d4eebc`)
- **工作目錄**：`/home/riverlupin/桌面/taihoku-1940`（本地 `main` 分支，**嚴禁自動 push `gh-pages`**）
- **立即首要任務**：**全部重來、從零嚴謹重建 S 級 #9 臺北公會堂（中山堂，1936 井手薰）**——禁止沿用舊版錯誤的階梯塔狀正面骨架，必須以既有 **1936 原始設計圖（正立面圖／一樓平面圖／縱剖面圖）＋ OSM 85 點輪廓＋ 49 張已驗證實照**為唯一依據，從第一輪骨架就做到正面配置與比例 100% 精準！

---

## 一、最高工作紀律（不可違反）

1. **遠端看圖鐵律（ALWAYS DISPLAY IMAGES INLINE IN CHAT）**
   - 使用者在遠端驗收，**每一輪重要檢查點與最終交件都必須把圖片複製到自己的 Artifact 目錄（`<appDataDir>/brain/<your-conversation-id>/...`）並在對話中用 `![說明](/絕對路徑)` 直接顯示圖片**，同時附上實照與模型圖並排對照。
2. **絕對誠實、禁止誇大、禁止自編裝飾**
   - 不得誇大品質或偽造分數；每個細節都必須對應實照或 1936 原圖。
   - **禁止用單張陰影照或腦補決定配色／裝飾**，必須交叉比對多張晴天正／側面實照。
3. **資源與硬體紀律**
   - **0 Colab CU**：現階段專注精細建模與高品質 Cycles AgX 母檔（`.blend` 內嵌 15 張 2K Poly Haven PBR），**不要動用 Colab，也不要提前 UV 烘焙 `.glb` 或降解析度**（先等使用者確認造型與配色）。
   - **本機 Blender 低負載執行**：一律使用
     ```bash
     OMP_NUM_THREADS=2 nice -n 19 ionice -c3 blender --background --threads 2 ...
     ```
     （本機為 Blender 4.2.23 LTS，720p 24spp Cycles AgX 約 `60–72s`、Peak RAM 僅 `~427 MB`，絕不拖垮主機）。
   - **GimoCenter RTX 2060 OptiX 自動佇列**：
     - 說明檔：`docs/TAIHOKU_1940_2060_RENDER_QUEUE_READY_20261229.md` 與 `docs/DOT_2060_PUBLIC_HALL_R4_20261230.md`
     - Linux 端送件程式：`/home/riverlupin/.local/share/taihoku2060/submit_2060.py`
     - 注意：Windows 端監看腳本在 8 小時安全計時後已於 `01:31` 自動停止（使用者目前在遠端暫無法重啟），且**嚴禁重複送出舊 ID `publichall_exp_R1_20261230_01`**。在本機跑 Cycles AgX + Nishita Sky + 內嵌 2K PBR 效果完全一致，每份 `.blend` 維持 `pack_all()` 打包以便 2060 重啟後隨時可送。
4. **統一日本時代稱謂**
   - 所有檔名、註解、UI、回報一律使用日本時代名稱（如：`臺北公會堂`、`臺灣總督官邸`、`臺北放送局`、`臺北幸町教會`、`臺北州立第一高等女學校`、`三井物產舊倉庫`、`臺灣總督府`）。
   - **1940 歷史純淨度**：臺北公會堂正面山牆中央為 **1940 臺北市徽圓形浮雕**，**嚴禁出現戰後金色「中山堂」三字與中華民國國旗**，也**不可建入戰後西側增建體量**。
5. **保留舊檔、不自動推 `gh-pages`**
   - 保留 `outbox/v5_run/taihoku_public_hall/taihoku_public_hall_r4.blend` 原封不動。
   - 所有完成品同步交付至 `/home/riverlupin/桌面/台北城/<建築名>/`。

---

## 二、已完成的 S 級地標盤點與剩餘佇列

### 已完成交付（`/home/riverlupin/桌面/台北城/` 與本地 `main`）
- `#1` 鐵道部（已完成，已修雙塔屋頂與一樓迴廊）
- `#2` 臺北州廳（`ffc137e`）
- `#3` 臺灣總督府博物館（`cc2278e`）
- `#4` 日本勸業銀行臺北支店（`b76dbf4`）
- `#5` 大阪商船株式會社（已修正塔樓位置）
- `#6` 臺北府城北門（`d7739e8`）
- `#7` 撫臺街洋樓（`0c799a5`，90/100）
- `#8` 臺灣總督官邸／臺北賓館（`3c2e75b`，10 輪完整精修 + 1913 原圖 + 2060 OptiX 驗證，`228,104 verts`，92/100）
  - 可重用巴洛克幾何元件庫：`scripts/lib_baroque_ornaments.py`
- 另已完成：第三代臺北驛、第二代臺北驛、臺北扇形車庫、行政院（均在桌面資料夾）

### 當前重做與後續 S 級佇列（一棟做完驗收過關再做下一棟）
1. **【本輪首要重做】#9 臺北公會堂（1936 井手薰，座標 `25.04319, 121.50979`）** — **正面配置完全重來！**
2. **#10 臺北放送局（JFAK／臺北二二八紀念館，1931，`25.04068, 121.51525`）** *(先檢查既有的 `research/tier_s_iterative/broadcasting_station/`)*
3. **#11 臺北幸町教會（濟南基督長老教會，1916 井手薰，`25.04225, 121.52028`）**
4. **#13 臺北州立第一高等女學校光復樓（1933，`25.03835, 121.51335`）**
5. **#14 三井物產舊倉庫（臺北記憶倉庫，1914，`25.04728, 121.51238`）**
6. **#15 臺灣總督府（依 Master Plan v4 放 S 級最後）**

### 已驗證之標準工作流（「5 輪多視角 Cycles AgX + 2K PBR + 1080p 結案」）
- **R1 骨架校準（最關鍵閘門！）**：直接對齊原始設計圖＋實照正立面／平面／四面體量比例，**第一輪就先輸出「正立面正交／平視圖」直接跟設計圖＋晴天正立面照逐格比對**，量體與開窗配置沒對準 95% 以上絕不進入細節！
- **R2–R3 主要建築立面與多視角早檢**：東南主視角＋正立面＋北面＋南面＋西背面＋屋頂俯瞰全部拉開檢查接縫與死角。
- **R4–R5 細部精雕、材質色準與 1080p 驗收**：修正所有死角與穿模後出 1080p（已實測 720p→1080p 僅 `2.27–2.31×` 耗時，非 5 倍）給使用者目視驗收。

---

## 三、前次失敗深度檢討：為什麼 #9 臺北公會堂正面整個配置錯掉？

使用者一眼指出「**正面整個配置都不一樣了啊啊 全部重來**」，回頭比對 `blueprints/03_臺北公會堂正立面圖.jpg`、`blueprints/02_1936_floor_plan_1f.jpg` 與 `commons/12_Taipei_Taiwan_Zhongshan-Hall-01.jpg.jpg`，前版 `scripts/sculpt_v5_taihoku_public_hall.py` 犯了 **5 個致命結構錯誤**：

1. **錯誤的「四層階梯伸縮盒」進深（最嚴重！）**
   - 舊版把東立面拆成 4 個往前大幅凸出的大箱子：`x = 33.8 → 41.0 → 48.5 → 58.0`（前後拉出整整 **24.2 公尺**！），導致左右多出兩根突出來的方塔，完全破壞原建築寬闊平齊的正立面！
   - **真實 1936 平面與正立面配置**：
     - 東立面主牆是**一整片寬闊平齊的階梯山牆面**（約 `45m` 寬），兩側的**三層樓高狹長拱頂樓梯間直窗**就**直接開在這片主牆面上**（位在兩顆菱形方勝外側），**不是凸出 7 公尺的獨立方塔**！
     - 左右最外側的側翼退縮在主牆面之後（從正面看是平順退後的兩側矮肩，且左下南側可見伸出去的 4 柱南側車寄）。
     - 菱形方勝正下方的 **2 扇 3F 帶小雨庇方窗**，也直接開在主牆面上、左右清晰可見，絕不會被凸出塊遮擋。
2. **2F 左右側翼與 2F 切角陽臺進深／開窗錯置**
   - 看 `03_臺北公會堂正立面圖.jpg` 與 `12` 號晴天照：
     - 中央 **2F 切角陽臺（45° 切角迴廊）** 正下方是 **1F 三拱車寄**，它只比主山牆往前略凸出一個門廳進深（約 `4–5m`），絕非舊版那樣凸出 14 公尺！
     - 2F 切角陽臺左右兩側的 2F 牆面（與切角陽臺緊鄰、略退一步），每側都有 **2 扇（或依實照 12 可見之 1–2 扇）整齊方窗**，頂部有細緻的紅瓦壓頂線，**不是**突兀的巨型階梯平台。
3. **1F 三拱車寄比例、石塊分縫與左右斜坡錯置**
   - 實照 `12` 與 `38` 顯示：1F 三拱車寄是**整片淺灰黃米白方塊洗石子（有清晰垂直＋水平方塊分割線，非單純橫條）**，寬度比 2F 切角陽臺略寬且低穩厚實，上方只有一條簡潔洗石子壓頂線；左右兩側是**平緩車道斜坡＋低矮花臺綠籬**（**絕對沒有**舊版左右兩塊莫名其妙懸空的混凝土大平板！）。
   - 車寄正面 4 根柱子上各有 1 盞**淺藍灰霧面格紋壁燈**（無黑孔），內部 3 扇禮儀木門為**矩形**（不可拱頂穿破車寄屋頂）。
4. **建築高寬比失真（太窄太高、不夠橫向大氣）**
   - 實照 `12` 的臺北公會堂正面寬厚穩重，中央 6 扇長拱窗＋6 扇圓牛眼窗緊密排列於中央區段，兩旁留出飽滿寬闊的北投十三溝面磚牆面與菱形方勝，山牆頂端坡度平緩、左右分兩段階梯微降。舊版把山牆做得太窄高、左右塞太滿。
5. **已確認的實照材質與色彩真相（可直接沿用，無需再踩雷）**
   - **2F 與 3F–4F 是同一款面磚**：北投淺綠卡其國防色十三溝面磚（約 `#9B9379`，晴天照 `12`、`31`、`38` 一致確認；**2F 不是深棕色**，只是 2F 切角陽臺屋簷下方的陰影）。
   - **2F 切角陽臺雨庇眉緣**：素面深灰綠混凝土／金屬（**沒有紅瓦**）。
   - **橘紅筒瓦壓頂位置**：僅在 **2F 陽臺上方齊平女兒牆頂端（含 5 處凸出紅瓦脊頭）**、主山牆頂脊線、以及左右階梯女兒牆頂端。
   - **菱形方勝下方小窗雨庇**：素面深灰綠（不是亮紅瓦）。
   - **6 扇拱窗拱心石鳳梨紋＋1940 臺北市徽**：素雅的淺米灰低浮雕石飾（不可用凸出紅陶大球；管件務必 `cap=True` 防止空心黑洞）。
   - **南側 1F 長雨庇**：亮面深翠綠中式琉璃筒瓦（實照 `18`）。
   - **大屋頂**：青灰綠站縫金屬大屋頂（`00_aerial_z19_centered.jpg`）。
   - **色彩空間防過曝經驗（重要！）**：Blender Principled BSDF Base Color 須做 `srgb_to_lin()` 轉換，並搭配中午 Nishita Sky（`sun_elevation ≈ 52°`、`exposure ≈ -3.1`）與去飽和 Poly Haven 貼圖 `MULTIPLY`，才不會像早期 2060 試跑那樣過曝泛白。

---

## 四、所有已蒐集之珍貴史料與資產位置（嚴禁浪費、直接取用！）

### 1. 臺北公會堂（#9）完整考證包（零重抓成本！）
目錄：`/home/riverlupin/桌面/taihoku-1940/research/tier_s/taihoku_public_hall/`
- **原始 1936 建築設計圖與史料（`blueprints/`，共 5 份，臺灣圖書館／開放博物館）**：
  - `blueprints/03_臺北公會堂正立面圖.jpg`（**必看！東面正立面黃金準繩**）
  - `blueprints/02_1936_floor_plan_1f.jpg`（**必看！1936 一樓平面圖，確認車寄／玄關／講堂／光復廳／南側車寄／西北附屬棟真實進深與配置**）
  - `blueprints/01_1936_longitudinal_section.jpg`（**必看！1936 縱剖面圖，確認樓高、大屋頂坡度與西側高度**）
  - `blueprints/04_臺北市公會堂.jpg`（`1920×1368` 高解析歷史外觀照）
  - `blueprints/05_臺北公會堂棟札.jpg`
- **航照與實測輪廓**：
  - `00_aerial_z19_centered.jpg`（Z19 屋頂正射空照）
  - `osm_footprint.json`（OSM `Way 232326529`，85 頂點精準測繪輪廓）
  - `SOURCES.md`（完整資料清冊與考證筆記）
  - `contact_verified_all.jpg`（49 張已驗證照總覽聯絡表）
- **49 張已驗證實照（`commons/`，已清除 25 張無關雜圖）— 必開關鍵照**：
  - `commons/12_Taipei_Taiwan_Zhongshan-Hall-01.jpg.jpg`（**最清晰晴天正立面基準照**）
  - `commons/13_Taipei_Taiwan_Zhongshan-Hall-01a.jpg.jpg`（正立面細部）
  - `commons/38_台北公會堂_1936.jpg.jpg`（**最清晰 1F 車寄＋2F 切角陽臺＋紅瓦脊頭近照**）
  - `commons/31_中山堂__原公會堂__1936落成__zhongshan_hall_-_panoramio.jpg.jpg`（晴天東南角實照）
  - `commons/11_Taipei_Taiwan_Zhongshan_Hall_20230712.jpg.jpg`（陰天東南角實照，注意 2F 陰影勿誤判色調）
  - `commons/14_Taipei_Taiwan_Zhongshan-Hall-02.jpg.jpg`（**北側立面完整實照**）
  - `commons/18_HengYang_Ro.jpg.jpg`（**南側立面＋翠綠琉璃瓦雨庇＋4 柱南側車寄實照**）
  - `commons/27_*`（車寄內部格柵天花與大門參考）
  - `commons/48_Front_view_of_Taihoku_Public_Hall_1940_01.jpg.jpg`（**1940 年正立面歷史老照片，確認日治原貌與市徽**）
  - `commons/54_Taiwan_Exposition__area_1__Taihoku__1935.jpg.jpg`（**1935 博覽會高空俯瞰照，確認西側與全區屋頂**）
  - `commons/57_公會堂01.jpg.jpg`（**1936 落成東南角歷史明信片**）

### 2. 共用 2K CC0 PBR 貼圖庫（15 張，零重抓成本）
目錄：`/home/riverlupin/桌面/taihoku-1940/assets_pbr/polyhaven/`
- 包含 `red_brick`、`gray_granite`、`washed_stucco`、`black_slate`、`oxidized_copper`、`dark_wood` 之 Albedo / Roughness / Displacement（2K）。
- 既有 Cycles AgX + Nishita Sky + PBR 節點寫法可參考 `scripts/exp2060_taihoku_public_hall.py` 的 `build_pbr_materials()` 與 `setup_cycles_agx()`（材質與燈光設定已校準通過，只需**徹底重寫建築幾何骨架**！）。

### 3. 後續建築既有考證資料
- `/home/riverlupin/桌面/taihoku-1940/research/tier_s/` 與 `/home/riverlupin/桌面/taihoku-1940/research/tier_s_iterative/` 內已存有部分其他地標的初步資料，開工下一棟前務必先盤點再利用。

---

## 五、給新 Session 的第一步開工指令

1. **先用 `read_file` 親自打開並精讀**：
   - `research/tier_s/taihoku_public_hall/blueprints/03_臺北公會堂正立面圖.jpg`
   - `research/tier_s/taihoku_public_hall/blueprints/02_1936_floor_plan_1f.jpg`
   - `research/tier_s/taihoku_public_hall/blueprints/01_1936_longitudinal_section.jpg`
   - `research/tier_s/taihoku_public_hall/commons/12_Taipei_Taiwan_Zhongshan-Hall-01.jpg.jpg`
   - `research/tier_s/taihoku_public_hall/commons/38_台北公會堂_1936.jpg.jpg`
   - `research/tier_s/taihoku_public_hall/commons/14_Taipei_Taiwan_Zhongshan-Hall-02.jpg.jpg`
   - `research/tier_s/taihoku_public_hall/commons/18_HengYang_Ro.jpg.jpg`
   - `research/tier_s/taihoku_public_hall/00_aerial_z19_centered.jpg`
   - `research/tier_s/taihoku_public_hall/osm_footprint.json`
2. **從零重寫乾淨的新建模腳本**（例如 `scripts/sculpt_v6_taihoku_public_hall.py`，保留舊版作對照但不沿用其錯誤階梯座標）：
   - **R1 骨架完成後立刻渲染「正面平視圖」＋「東南街角」＋「屋頂俯瞰」**，逐格核對 `03_臺北公會堂正立面圖.jpg`、`02_1936_floor_plan_1f.jpg` 與 `12` 號晴天照（長寬高比、東立面主牆平齊度、左右三層樓梯間細長拱窗位置、菱形方勝與其下方帶雨庇小窗、2F 切角陽臺與左右翼開窗數與進深、1F 三拱車寄寬度與左右斜坡），**確認結構配置 100% 正確才進 R2–R5 精雕**。
3. 完成後輸出 1080p Cycles AgX 多視角圖與打包 `.blend` 至 `/home/riverlupin/桌面/台北城/臺北公會堂/`，並**把實照與新模型多視角圖直接顯示在對話裡**向使用者驗收。

---

> **2026-12-30 新增永久鐵則（必讀）**：所有階段輸出、升級比較、改善修復與終版交付，一律必須執行「**對話內嵌 ＋ Google Drive 分類同步上傳（可整包刪除）**」、附「最大進步前後對照圖」與「終版代表實照對照總表」、填妥誠實成本與客觀自評報告，並支援三級遠端 3D 旋轉預覽方案。完整規範見 [`docs/IRON_RULE_VISUAL_REVIEW_AND_GDRIVE_DELIVERY.md`](IRON_RULE_VISUAL_REVIEW_AND_GDRIVE_DELIVERY.md)。
