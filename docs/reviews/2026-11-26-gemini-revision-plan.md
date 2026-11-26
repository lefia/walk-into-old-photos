# 規劃文件修改計畫書（Walk Into Old Photos）

> **適用範圍**：[docs/interfaces.md](interfaces.md)、[docs/spec.md](spec.md)、[docs/decisions.md](decisions.md)、[TASKS.md](../TASKS.md)、[AGENTS.md](../AGENTS.md)，以及順手同步 3 行 [tests/README.md](../tests/README.md) 避免合約測試敘述漂移。
> **語言原則**：本計畫書以繁體中文供你審閱；實際寫入上述 6 份 repo 文件時，會嚴格遵守 `AGENTS.md` 語言規範，**一律以英文撰寫**（僅保留 `"部分畫面為 AI 生成"` 浮水印字串與既有的組員姓名）。

---

## 一、動手修改前需先拍板的 5 個決策點

以下 5 項各有預設建議；若你沒有異議，批核時回覆「全照建議執行」即可：

| 編號 | 決策項目 | 建議方案（預設） | 備選方案 |
| --- | --- | --- | --- |
| **D1** | M2 Fallback 與 M3 的依賴關係 | **維持 `M1→M2→M3→M4→M6` 順序**，將 M2 Fallback 改為純分位數映射（2nd/98th percentile → 1.5–15 m），完全不依賴 M3，M2 與 M3 可平行開發 | 調整管線順序為 `M1→M3→M2→M4→M6`，讓 M2 Fallback 讀 `person_alpha.png` 校準 2.0 m |
| **D2** | M6 背景 3D 網格 Z-buffer 光柵化方式 | 允許在降採樣網格（`stride=2`）上用 **`numba` JIT CPU z-buffer**（零 OpenGL/EGL 跨平台坑，Windows 與 Colab 行為一致，所有 $K[R \mid t]$ 仍自己寫） | 使用 **`moderngl`** 做三角形光柵化（需在 Colab 設定 headless EGL context） |
| **D3** | 12/03 MVP 的 M1 範圍瘦身 | **12/03 前 M1 僅做縮放至 ≤1536 px（8 的倍數）+ 輕量去噪／可選 `cv2.inpaint` + 低解析度（`<1536 px`）才跑 Real-ESRGAN**；BOPBL、`face_restore`、`colorize` 全移至 P2（12/04 後） | 保留 BOPBL 於 P0（高風險：依賴衝突與 11/28 跳票風險大） |
| **D4** | M5 開發順序與 SVD 法律門檻 | **11/27 前先確認 SVD 授權 vs USR IP 條款**；同時讓 Petlu **先實作 procedural flow fallback** 保底，授權通過且 11/29 前測通 T4 才上 SVD | 維持先測 SVD、後寫 procedural fallback |
| **D5** | 12/03 前人力重分配與照片保底量 | 拉進 **Lonappan** 在 11/27–11/29 寫 `tests/` 合約測試與 M6 逆變換測試（與 Exp 1 共用）；12/02 晚間門檻改為「**保底 6–8 張、目標 10–15 張**」 | 維持原分工與 10–15 張硬門檻 |

---

## 二、逐檔修改明細（依相依順序）

### 檔案 1：[docs/interfaces.md](interfaces.md)（最優先，所有模組的唯一事實來源）

1. **修正 `samples/golden/` 與 `photos/<id>/` 路徑規則（L3–L4）**
   - 明確規定：各模組只讀寫傳入的 `photo_dir`；`samples/golden/` 僅存放公開輸入檔（`original.png`、`consent.json`、`motion_mask.png`、`story.txt`）；`run.py --photo golden` 自動將缺漏輸入複製到 `photos/golden/` 後於該目錄執行，絕不污染 git。
2. **修正介面契約表各列（L9–L29）**
   - `original.png`：註明由 M0 前處理套用 EXIF 轉正並轉成 3 通道 RGB `uint8`。
   - `restored.png`：增加要求 **`H` 與 `W` 必須為 8 的倍數**（一次滿足 H.264 `yuv420p` 偶數要求與 LaMa 需求，避免 M6 額外裁切偏移內參）。
   - `bg_depth.npy`：將 `Inside dilated mask: ≥ person depth` 精確改為 `Inside person_alpha >= 128: bg_depth[y, x] >= depth[y, x]`。
   - `motion_mask.png`：補註「`dilated_person_mask` 統一由 `src.common.masks.dilate_person_mask(person_alpha, radius_px)` 產生（`alpha >= 128`，橢圓半徑預設 15 px）」。
   - `bg_frames/NNNN.png`：補註「使用 inward-only feathering，確保 `motion_mask == 0` 處與 `bg_rgb.png` 逐位元相同」。
   - `camera.json`：補齊實際欄位 `{"path", "frames", "fps", "max_translation_ratio", "max_angle_rad", "zoom_factor"}`，並標註「由 M6 依 `cfg["camera"]` 寫出；若該照片目錄已手動放置 `camera.json` 則優先採用」。
   - `poses.npy`：補註座標系為 **OpenCV 右手系（`+X` 右、`+Y` 下、`+Z` 前）**，矩陣為 `camera-from-world`（`X_i = R_i X_0 + t_i`）。
   - `out_25d.mp4` / `out_dynamic.mp4`：明確標示 `out_dynamic.mp4` 由 M6 直接將 `"部分畫面為 AI 生成"` 燒錄至影格。
   - `meta.json`：規定根結構為 `{"runs": [{module, model, version, seed, seconds, timestamp}]}`，統一透過 `src.common.io.append_meta()` 寫入。
3. **補齊 `consent.json` 執行語意（L47–L48）**
   - 增加：`requested mode not in consent["modes"]` → `run.py` 報錯離開。
   - 說明 `deceased_in_photo`：倫理／人工覆核標記；當為 `true` 時預設禁止 `face_restore`。
4. **修正 M7 函式介面與輸出路徑（L29、L50–L55）**
   - 固定繪本輸出為 `outputs/book/index.html` + `outputs/book/media/`。
   - 明確列出 M7 兩個進入點：`run(photo_dir, cfg)`（單張 ASR）與 `build_book(photo_dirs, out_dir, cfg)`（跨張產出繪本）。
5. **新增 `configs/default.yaml` 標準 Schema（L57 下方）**
   - 定義全組統一的巢狀鍵名（`mode`、`frames`、`fps`、`m1.*`、`m2.*`、`m3.*`、`m4.dilate_px`、`m5.*`、`camera.*`、`eval.person_diff_threshold`），消除各模組自創 key 的風險。

---

### 檔案 2：[docs/spec.md](spec.md)

1. **對齊第 2 節時程與 P0/P1/P2 優先級（L12–L23）**
   - 12/02 晚間設為「保底 6–8 張（目標 10–15 張）2.5D + 繪本完成」門檻；12/03 專責 code freeze 與中文企劃完稿。
   - 將 M1 的 BOPBL、`face_restore`、`colorize` 標註為 P2（12/04 後），M4 鎖定 `simple-lama-inpainting`。
2. **修正 M0–M5 技術規格（L36–L75）**
   - **M0**：補上掃描／手機檔 EXIF 轉正 + 灰階/RGBA 轉 3 通道 RGB 並輸出 `original.png`。
   - **M1**：寫明 Real-ESRGAN ×2 **僅在輸入長邊 `< 1536 px` 時執行**；輸出長邊 ≤ 1536 px 且長寬為 8 的倍數；若啟用 `face_restore` 且最低 ArcFace 相似度低於門檻，記錄警告並自動退回未修臉版本。
   - **M2**：修正 Fallback 公式，改為 2nd/98th percentile 正規化 + 逆深度線性映射 + `np.clip` 確保嚴格 `> 0`（不依賴 M3，消除負深度／除以零問題）。
   - **M4**：改用 `simple-lama-inpainting`；引用共用的 `dilate_person_mask()`；明確規範 `bg_depth.npy` 在 `person_alpha >= 128` 內滿足 `bg_depth >= depth`。
   - **M5**：改為 **inward-only feathering**（距離變換向內羽化，`motion_mask == 0` 處嚴格為 0）；補寫 SVD 在 T4 16 GB 上的工作解析度（64 倍數、最高 `1024×576`、`enable_model_cpu_offload()`、`decode_chunk_size=2`）與輸出精確 `N = cfg["frames"]` 影格（生成 `ceil(N/2)` 幀 ping-pong 或 `N` 幀尾端 cross-fade）後放大回 `(H, W)`。
3. **重寫 M6 相機模型與合成規格（L76–L86）**
   - 明定 **OpenCV 右手座標系**（`+X` 右、`+Y` 下、`+Z` 前）與 `X_i = R_i X_0 + t_i`（特別註明相機前進 `+dz` 對應 `t_z = -dz`）。
   - 以 **`K_out` 焦距縮放（`zoom_factor`，預設 `1.06`）取代事後 `crop/zoom`**，使人物 Homography $H_i = K_{\text{out}}(R_i + t_i \mathbf{n}^T / d) K^{-1}$ 精確可逆。
   - 背景 3D 網格補上深度斷裂剔除（相鄰頂點深度比超過 `1.15` 則丟棄三角形，避免橡皮布拉扯）及降採樣光柵化策略（依決策 D2）。
   - 人物平面補上：(a) 平面方程式 $\mathbf{n}^T X_0 = +d$；(b) `person_alpha` 全零時直接跳過；(c) `restored.png` 用 `BORDER_REPLICATE`、`person_alpha.png` 用 `BORDER_CONSTANT (0)` 避開畫面邊界黑邊；(d) 標註 v0.1 已知限制（人物前方遮擋物、多人不同深度合併為單一平面）。
   - 參考深度 `d_ref` 改為**人物中位數深度 `d`**（無人時取 `depth.npy` 第 20 百分位，限制於 `[1.0, 10.0]` m），取代原本會爆炸的「場景中位數深度」。
   - 給出 `dolly_in`、`pan_lr`（正弦迴圈、frame 0 = identity）、`orbit_small`（繞人物 3D 質心 `P` 旋轉、`t = (I - R) @ P`）三條路徑的精確公式。
   - 明確補上：`out_dynamic.mp4` 由 M6 以 Pillow + 繁體中文字型燒錄 `"部分畫面為 AI 生成"`，H.264 編碼指定 `crf=18`。
4. **修正 M7、非功能需求、驗收條件與待決事項（L88–L129）**
   - M7 檔名統一改為 `outputs/book/index.html`；明訂僅顯示 `story.txt`，缺少時顯示空白引言（絕不顯示未校對的 `story_raw.txt`），且若 `story.txt` 已存在則跳過 Whisper。
   - L96 `meta.json` 改為由各模組透過 `src.common.io.append_meta()` 寫入。
   - L120 驗收條件 #3 改為：**以 $H_i^{-1}$ 逆變換後，在侵蝕 5 px 的人物核心遮罩（`person_alpha == 255`）內評估**；編碼前影格 MAD `< 3/255`（或 H.264 解碼後 `< 8/255`）。
   - Section 8 補入 `TASKS.md` 中的「尚未選定 `samples/golden/` 公開照片」並將 SVD 授權確認期限提前至 **11/27**。

---

### 檔案 3：[docs/decisions.md](decisions.md)

1. **修正既有一筆決策（L7）**：將 `2.5D has no GPU risk` 改為 `2.5D avoids SVD's VRAM and license risk; each M1–M4 model fits in 16 GB T4 when unloaded between modules`。
2. **新增本次審查拍板的架構決策（置頂，最新優先）**：
   - `K_out` zoom 取代後裁切以維持 $H_i$ 可逆與驗收測試一致性。
   - M6 統一採用 OpenCV 座標系 + `numba`（或 `moderngl`）薄光柵化層。
   - M2 Fallback 解耦 M3，改採百分位正規化 + clamp 防止負深度。
   - M1 在 12/03 MVP 階段暫緩 BOPBL / `face_restore` / `colorize`，M4 採用 `simple-lama-inpainting` 避開依賴地獄。
   - M5 採 inward-only feathering，且先交付 procedural flow fallback 再串接 SVD。
   - `samples/golden/` 僅存公開輸入，執行產物統一落於 `photos/golden/`。

---

### 檔案 4：[TASKS.md](../TASKS.md)

1. **調整 Owners 表（L7–L13）**
   - `邱晏鈞`（M1/M3/M4）：將下一步聚焦在 MVP 輕量 M1 + YOLOv8/SAM2 + `simple-lama-inpainting`，先跑通 `golden`。
   - `Petlu`（M5）：先於 11/28 完成 procedural flow fallback；11/27 確認 SVD 授權後再測 Colab T4。
   - `Lonappan`（Eval + **協助 `tests/`**）：新增 11/27–11/29 支援 `tests/` 合約測試與 M6 逆變換測試（依決策 D5）。
   - `方廷原`（M0/M7/中文企劃）：註明 12/02 保底 6–8 張（目標 10–15 張）含家屬校對文字。
   - `Lefia`（M2/M6/整合）：明確列出建置 `run.py`、`src/common/`、`configs/default.yaml` 與 `samples/golden/` 最小輸入。
2. **調整 Milestones 表（L17–L27）**
   - 新增 **2026-11-27（Fri）緊急門檻**：選定 `samples/golden/` 照片並提交最小輸入；確認 SVD 授權與 USR IP 條款。
   - 對齊 12/02 晚間（保底 6–8 張 2.5D + 繪本）與 12/03（Code freeze + 中文企劃定稿）。
3. **更新 Open questions（L29–L34）**：為「選定 golden sample」與「SVD 授權」加上明確期限（11/27）。

---

### 檔案 5：[AGENTS.md](../AGENTS.md)（維持精簡在 85–95 行內）

1. **合併重複與清理過渡文字**：合併 L14–L19 與 L73 的「先讀文件」指示，移除 L49–L50 過渡期括號註記。
2. **修訂 Hard Rules（L21–L38）**
   - **Rule 2**：改為「**未經使用者明確同意，不得擅自修改 `docs/interfaces.md` 或推翻 `docs/decisions.md`**；若需改契約，先停下來提案」。
   - **Rule 4**：明確共用檔邊界——「編輯 `run.py`、`src/common/`、`configs/default.yaml` 前先詢問；新增套件至 `requirements.txt` 前確認相容性」。
   - **Rule 5**：切清權責——「M6 負責將 `"部分畫面為 AI 生成"` 燒錄至 `out_dynamic.mp4`；M7 負責在 `outputs/book/index.html` 頁面標示 AI 使用聲明」。
3. **修正 Commands 與 Layout（L39–L69）**
   - Layout 補上 `configs/default.yaml`；修正 `samples/golden/` 註解為「僅存公開輸入，執行輸出寫入 `photos/golden/`」。
   - Commands 補上 `--photo golden` 自動複製輸入到 `photos/golden/` 的說明，並補上 `python run.py --build-book`。
4. **強化 `How to work`（L71–L85）**
   - 明確 M6 允許薄光柵化層（依決策 D2），但相機內外參、反投影與平面 Homography 必須以 NumPy/OpenCV 顯式實作。
   - 新增兩條 CV/GPU 防呆規則：
     - 一律使用 `src/common/io.py` 讀寫影像與深度（禁止裸用 `cv2.imread/imwrite` 造成 BGR/RGB 反轉）。
     - 每個使用 GPU 的模組在 `run()` 結束時必須釋放模型與顯存（`del model; gc.collect(); torch.cuda.empty_cache()`）。

---

### 檔案 6（順帶同步）：[tests/README.md](../tests/README.md)

- 同步 3 處敘述，避免與修訂後的 `interfaces.md` / `spec.md` 衝突：
  1. 測試目標改為 `photos/golden/`（輸入來自 `samples/golden/`）。
  2. `bg_depth.npy` 檢查範圍改為 `person_alpha >= 128` 內 `bg_depth >= depth`。
  3. 人物逆變換測試改為在侵蝕 5 px 的核心遮罩上用 `H_i⁻¹`（含 `K_out`）檢查。

---

## 三、修改完成後的自我驗證清單

套用完所有文件修訂後，我會逐項核對以下 6 點再回報給你：
- [ ] **零跨檔矛盾**：`golden` 路徑、M7 檔名與介面、AI 標記權責、`meta.json` 寫入方式、12/02 vs 12/03 截止日在 6 份文件完全一致。
- [ ] **M6 數學自洽**：座標系（OpenCV）、外參定義（`X_i = R_i X_0 + t_i`）、平面方程式（`nᵀ X_0 = +d`）、`K_out` 縮放、`H_i` 與逆變換驗收測試彼此精確吻合。
- [ ] **無隱性介面斷裂**：`configs/default.yaml`、`dilate_person_mask()`、`consent.json` 所有欄位、無人物（全零遮罩）與無音檔（缺 `story.m4a`）情境均有定義。
- [ ] **12/04 範圍可行**：P0 範圍已去除依賴地獄與法律盲區，且關鍵路徑分工平衡。
- [ ] **`AGENTS.md` 精簡度**：總行數控制在 ≤ 95 行，無重複指示、無未定義共用檔邊界。
- [ ] **語言規範**：repo 內 6 份文件全部維持英文（僅保留中文 AI 標籤與既有組員姓名）。
