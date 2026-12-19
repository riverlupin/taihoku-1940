# 階段二：開源 Skills（`.agents/skills/`）與無介面 MCP 工具掛載指南

> **誠實狀態宣告**：`mcp_config.json` 為可直接複製到 `~/.gemini/config/mcp_config.json` 的設定範本，其中外部付費／需憑證之 MCP 服務（GitHub、Comfy Cloud、Replicate、Fal.ai、SSH 遠端主機）目前**尚未填入您的金鑰或實際連線測試**；唯有 **Antigravity 原生內建的 Google Drive 外掛（`gdrive` CLI）** 與本機 **Headless Blender 4.0.2** 已在目前雲端沙盒中完成實測可用。

---

## 一、已配置之 `.agents/skills/` 技能包清冊

本專案已依 Antigravity 官方 Customization 規範建立 `.agents/skills/<name>/SKILL.md`（專案級自動掃描，優先權高於全域設定）：

| Skill 目錄名稱 | 核心用途 | 建議觸發指令／語句 | 參考開源專案來源 |
| :--- | :--- | :--- | :--- |
| **`taihoku-3d-xyz-calibration`** | 單一真理路網 `roadNetwork.ts`、道路與建築 XYZ 防偏移稽核、防路面 Z-fighting、Three.js Y-Up ↔ Blender Z-Up 座標轉換與 GLB 匯出 | 「校正 XYZ」、「檢查道路建築偏移」、「匯出 GLB 給 Blender」 | `freshtechbro/claudedesignskills` (`blender-web-pipeline`) |
| **`blender-bpy-headless-automation`** | 無頭版 Blender 4.x (`blender --background --python`) 腳本生成、非均勻縮放套用、`BEVEL` 倒角與 `WEIGHTED_NORMAL` 硬表面補強、跨版本 4.0/4.2 API 防呆 | 「寫 bpy 腳本」、「模型倒角補強」、「批次展開 UV」、「Blender 背景算圖」 | `TMHSDigital/Blender-Developer-Tools`、`ProfRino/Blender-MCP-Assembly-Skill`、`AuroraRyan0301/Blender-Visualization-Skill` |
| **`pbr-material-normal-baking`** | Cycles CUDA/OptiX 四通道 PBR 烘焙（Albedo、Roughness、OpenGL Tangent Normal Map、AO）、ORM 通道打包給 Three.js、堀込憲二 1940 磁磚去飽和色票與風化髒漬節點 | 「烘焙 PBR 貼圖」、「法線貼圖烘焙」、「建立磨損髒漬節點」、「生成 AO 貼圖」 | `RobLe3/cc-blender-skill` (`blender-materials`) |
| **`taihoku-1940-art-research`** | 1945 美軍 A.M.S. L991 地圖疊圖矩陣、26 張歷史典藏老照片查核、時代分期（1938/1940/1945）與反時代錯置禁忌、無縫貼圖生圖 Prompt 規範 | 「考證建築外觀」、「對照 1945 美軍地圖」、「生成歷史貼圖參考」 | 專案規格書 `TAIHOKU_1940_FULL_TECHNICAL_SPEC.md` |

---

## 二、無介面（Headless / Streamable HTTP）MCP 掛載說明

在 Antigravity 中，將 [mcp_config.json](../mcp_config.json) 中需要啟用的項目複製至全域設定 `~/.gemini/config/mcp_config.json`（或透過介面 **Additional Options (`...`) > MCP Servers** 檢視狀態）。

> **重要傳輸協定提醒**：Antigravity 支援 **Stdio** 與 **Streamable HTTP**（`/mcp`），**不支援**舊版 HTTP+SSE（`/sse`）。若第三方服務僅提供 `/sse` 端點，請改用官方 Stdio 套件或透過 `npx -y mcp-remote <SSE_URL>` 橋接。

### 1. 檔案與雲端同步類（防沙盒銷毀遺失）
- **方案 A（最推薦・零設定）— Antigravity 原生 OAuth 插件**：
  - **Google Drive**：目前沙盒已原生掛載 `gdrive` CLI（已登入，可直接下載／上傳備份至您的雲端硬碟）。
  - **GitHub**：建議直接在 Antigravity Customizations 頁面連接原生 GitHub 外掛，即自動取得 `gh` CLI 與 `git push` 權限，免手動管 PAT。
- **方案 B（通用 MCP 範本）**：
  - `github-remote`：GitHub 官方託管 Streamable HTTP 端點 `https://api.githubcopilot.com/mcp/`（來源：`github/github-mcp-server`）。
  - `google-drive-mcp`：開源 Stdio 伺服器 `@piotr-agier/google-drive-mcp`（來源：`piotr-agier/google-drive-mcp`，需於 Google Cloud Console 建立 OAuth Desktop 憑證 JSON）。

### 2. 視覺與生圖考證類（無縫貼圖 & 歷史立面參考）
- **`comfy-cloud`**（Streamable HTTP：`https://cloud.comfy.org/mcp`，來源：`Comfy-Org/comfy-mcp`）：
  - 直接把 ComfyUI 貼圖增強／Tileable Seamless Texture／PBR 估算工作流丟到 Comfy Cloud GPU 執行，**無需本機顯卡**。
- **`replicate-textures`**（Stdio：`npx -y replicate-mcp@latest`，來源：Replicate 官方 MCP）：
  - 填入 `REPLICATE_API_TOKEN` 後可直接呼叫 Flux / SDXL Tileable Texture、高清放大器與 Normal/Roughness 估算模型。
- **`fal-ai-textures`**（Stdio：`uvx fal-mcp-server`，來源：`raveenb/fal-mcp-server`）：
  - 填入 `FAL_KEY` 後可快速生成正交無透視建築立面參考與無縫材質底圖。

### 3. 遠端算力橋接類 & 無頭 Blender MCP
- **`remote-gpu-ssh`**（Stdio：`npx -y @aiondadotcom/mcp-ssh`，來源：`aiondadotcom/mcp-ssh`）：
  - 適用於 RunPod、Vast.ai、雲端 GPU VM，或透過 Cloudflare Tunnel / ngrok 暴露 SSH 的遠端 GPU 環境，可由 Agent 直接遠端下達 `blender --background --python` 算圖指令。
- **`blender-headless`**（Stdio：`github.com/sandraschi/blender-mcp`，FastMCP 無頭自動化）：
  - ⚠️ **架構提醒**：社群最常見的 `ahujasid/mcp-for-blender`（原 `blender-mcp`）依賴「桌面版 Blender 開啟 3D Viewport 並在 `localhost:9876` 監聽 Socket」，**無法在無螢幕雲端 Linux 沙盒運行**。本專案因此改採「直接 CLI `blender --background --python` + FastMCP 無頭橋接」雙軌設計。
