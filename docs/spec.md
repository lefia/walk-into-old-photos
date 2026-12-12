# Spec: Walk Into Old Photos

Status: v0.4 (2026-11-30), reminiscence album back in scope. Owner of this file: Lefia.

## 1. Goal

Input one old photo. Output a ~3 s video in which a virtual camera moves gently through the scene,
optionally with background elements (trees, water, clouds) moving. **The person in the photo is never
altered by a generative model**: faces stay exactly as in the original.

Everything uses resources available online: public-domain / openly licensed old photos and public
datasets. No private photos, no recordings, no user study.

Deliverables:

1. USR competition entry (2026-12-04, 學習成果展示組 — **submitted**): Chinese slides / PDF with
   interface mock-ups + AI-use statement + photo credits table + videos (+ album screenshots). No
   source code attached (not required by the rules; ultralytics is AGPL-3.0, see T-16). Preliminary
   results 2026-12-11; finished product shown live at the final on 2026-12-19.
2. Course final report and presentation (**2026-12-16**): method (offline M6 + real-time WebGL 2
   viewer) + Experiments 1 and 2.

## 2. Scope and priorities

| Priority | Item | Target date |
| --- | --- | --- |
| P0 (MVP) | 2.5D mode end-to-end (M1→M2→M3→M4→M6) on the golden photo | 2026-11-29 |
| P0 | Same pipeline on 10–15 public photos (floor 6) | 2026-12-02 night |
| P0 | Reminiscence album page (5.7) for every processed photo (2D page `T-15`; replaced by the 3D album, `T-22`) | 2026-12-03 |
| P0 | Code freeze; Chinese write-up + AI-use statement | 2026-12-03 |
| P1 | Dynamic mode on 2–3 photos: M5 `procedural` (SVD scoped to Exp 1(a) in `eval/` only, see `docs/decisions.md` 2026-12-10) | 2026-12-02 (Done) |
| P1 | Interactive WebGL 2 3D album (`src/album3d.py`, real-time counterpart to M6) | 2026-12-12 |
| P1 | Experiment 1 (three versions, incl. Exp 1(a) SVD baseline in `eval/`) and Experiment 2 (NYU aging) | 2026-12-14 |
| P0 | Course final report and slides (English) | 2026-12-16 |
| P1 | SAM 2 mask refinement in M3 | 2026-11-29 |
| P2 | Real-ESRGAN, interactive demo UI | when time allows |
| Out of scope | User study with elders, private family photos, audio, invented story text (captions in the elder's voice), colorization, face restoration, face animation, BOPBL scratch removal | — |

**Compute.** GPU work runs on the lab GPU server (RTX 2080 Ti 11 GB and RTX 3090 24 GB, driver 580,
CUDA 13.0; set `CUDA_DEVICE_ORDER=PCI_BUS_ID` with `CUDA_VISIBLE_DEVICES`, see T-04). Colab
(Lefia's ~200 compute units, L4 / A100) is the fallback. M1–M4 and M6 each fit a 16 GB GPU when the
model is freed between modules; M6 itself is CPU. SVD (T-17) needs ≥ 16 GB with
`enable_model_cpu_offload()`, ≥ 24 GB without. The server is shared: check `nvidia-smi`, set
`CUDA_VISIBLE_DEVICES`, and log GPU type and runtime in the task notes.

## 3. Data

- Source: public-domain or openly licensed old photos that show at least one person, e.g.
  Wikimedia Commons (public domain / CC0 / CC BY), Library of Congress, Smithsonian Open Access.
  Prefer Taiwanese photos where a PD/CC0 one exists (shared-era reminiscence); fill the rest from
  other archives. Taiwan protects photographs for 50 years after publication, and many Taiwanese
  archive photos are CC BY-NC*, which is not allowed.
  Prefer black-and-white or faded prints with people outdoors (trees, water, sky help dynamic mode).
- Each photo lives in `samples/<id>/` (committed) with `original.png` and `source.json`
  (schema in `docs/interfaces.md`). A photo without a valid `source.json` is not processed.
- One of them is the golden sample `samples/golden/`, used by tests and as the first target for
  every task.
- NYU Depth V2 official test split (654 images) for Experiment 2.

## 4. Modes

- `25d`: background static, camera moves. Skips M5.
- `dynamic`: as `25d`, but the background texture per frame comes from M5.
- Both produce N frames (default 25 at 8 fps ≈ 3 s).

## 5. Module requirements

Each module is `src/mX_*.py` exposing `run(photo_dir: Path, cfg: dict) -> None` and reads/writes only
the files listed for it in `docs/interfaces.md`. `run.py --photo <id>` copies `samples/<id>/` inputs
into `photos/<id>/` (gitignored) and runs there. Every module appends one entry to `meta.json` via
`append_meta()`. GPU modules free their model at the end of `run()`.

### M1 Prepare
- Scale so the long side ≤ `m1.max_long_side` (1536 px), convert to 3-channel RGB uint8.
- Crop at most 7 px from bottom/right so H and W are multiples of 8 (H.264 and LaMa friendly; keeps
  `cx, cy` valid).
- Optional light denoise (`m1.denoise`). Real-ESRGAN ×2 only if enabled (`m1.esrgan: true`, P2) and
  input long side < 1536 px.

### M2 Depth
- Default `m2.model: depthpro` (Depth Pro): metric depth + focal length → `depth.npy` (meters), `K.json`.
- Fallback `m2.model: depth_anything_v2` (relative inverse depth `disp`):
  1. `p2, p98` = 2nd / 98th percentile of `disp`; if `p98 - p2 < 1e-6`, use constant depth `far_m`.
  2. `s = clip((disp - p2) / (p98 - p2), 0, 1)`.
  3. `1/depth = 1/far_m + s · (1/near_m − 1/far_m)`, so depth ∈ [`near_m`, `far_m`] = [1.5, 15] m.
  4. `K` from horizontal FOV `m2.fov_deg` (55°), `cx, cy` = image center; `K.json.source = "fov"`.

### M3 Segment
- YOLOv8-seg, class `person`, confidence ≥ `m3.yolo_conf` (0.4); union of all person masks.
  Run at input sizes 640, 1536 and 2048; the larger two only add people shorter than 0.4 of the image height.
  Group photos may set a lower `m3.yolo_conf` in their own `config.yaml`.
- Soft alpha: feather the binary mask by `m3.feather_px` (Gaussian). Interior stays 255.
- No person found → all-zero `person_alpha.png` (pipeline continues, person layer skipped).
- Then refine with SAM 2 using the YOLO boxes as prompts (`m3.refine: sam2`, default), via ultralytics
  (`SAM("sam2_b.pt")`), so no separate SAM 2 install. If SAM 2 fails, fall back to the YOLO mask.

### M4 Inpaint
- `mask = dilate_person_mask(person_alpha, m4.dilate_px)` (shared helper).
- RGB: LaMa (`checkpoints/big-lama.pt`, the `simple-lama-inpainting` TorchScript checkpoint loaded with
  `torch.jit.load`; auto-downloaded, gitignored) → `bg_rgb.png`. Do not install the package (pins Pillow 9).
- Depth: `cv2.inpaint` (Telea) on depth inside `mask`, then `np.maximum(bg_depth, depth)` where
  `person_alpha >= 128` → `bg_depth.npy`. Outside `mask`, `bg_depth == depth`.

### M5 Background motion (dynamic mode only)
- Input `motion_mask.png` from `samples/<id>/` (hand-drawn, any size; M5 resizes it with
  nearest-neighbour to (H, W)). M5 then removes any overlap with the dilated person mask:
  `motion_mask &= ~dilated_person_mask`.
- Default `m5.method: procedural` (no GPU): one flow direction for the whole mask,
  `m5.flow_px = [dx, dy]` pixels per loop. Frame i: two copies of `bg_rgb.png` displaced along the
  flow by phases `i/N` and `i/N + 0.5` (via `cv2.remap`, wrap-around), cross-faded with a triangle
  weight so the loop is seamless.
- `m5.method: svd`: **deferred from the product pipeline** (team decision 2026-12-10). Product dynamic
  mode uses `procedural` only; SVD img2vid-xt is used exclusively in `eval/` for the Exp 1(a)
  full-generative baseline (`T-17`), where it runs on `restored.png` resized to fit 1024×576 (long
  side 1024, orientation kept, sides multiples of 64) with fixed seed and `enable_model_cpu_offload()`
  on GPUs under 24 GB.
- Compositing, inward-only feathering:
  `w = clip(distanceTransform(motion_mask) / m5.feather_px, 0, 1)`,
  `frame = w · moved + (1 − w) · bg_rgb`. Where `motion_mask == 0`, pixels are bitwise `bg_rgb.png`.

### M6 Virtual camera + compositing (core CV part)

**Coordinates.** OpenCV axes: `+X` right, `+Y` down, `+Z` forward. World = camera 0. Frame i pose
(camera-from-world): `X_i = R_i X_0 + t_i`, stored in `poses.npy`. Moving forward by `dz` gives
`t_z = −dz`.

**Intrinsics.** `K` from `K.json`. Output `K_out` = `K` with `fx, fy` × `camera.zoom_factor`
(default 1.08), same `cx, cy`. Both layers render with `K_out` (no post-hoc crop), so frame 0 is the
input zoomed by `zoom_factor`.

**Reference depth.** `d` = median of `depth.npy` where `person_alpha >= 128`. No person →
`d` = 20th percentile of `depth.npy`, clipped to [1.0, 10.0] m. Amplitude `A = camera.max_translation_ratio · d`.

**Camera paths** (`i = 0 … N−1`; if N = 1, the only pose is identity):
For the 12/04 entry use only `dolly_in` and `pan_lr`; `orbit_small` exposes larger holes.

- `dolly_in`: `u = i/(N−1)`, `s = 3u² − 2u³` (smoothstep), `R_i = I`, `t_i = (0, 0, −A·s)`.
- `pan_lr`: `R_i = I`, `t_i = (−A·sin(2πi/N), 0, 0)`.
- `orbit_small`: `θ_i = camera.max_angle_rad · sin(2πi/N)`,
  `R_y(θ) = [[cos θ, 0, sin θ], [0, 1, 0], [−sin θ, 0, cos θ]]`, `R_i = R_y(θ_i)`, `t_i = (I − R_i)P`,
  where `P = (0, 0, d)` (rotation about a vertical axis through the subject depth on the optical axis).

**Background layer.** Unproject `bg_depth.npy` with `K` on a grid of stride `m6.mesh_stride` (2) to a
triangle mesh. Drop a triangle whose max/min vertex depth ratio > `m6.depth_break_ratio`
(1.15, tunable starting value). Project with `K_out[R_i | t_i]`, rasterize with a z-buffer
(`numba` allowed for the raster loop only; camera model, projection and homography in plain NumPy).
Fill small holes with `cv2.inpaint` (Telea). Texture = `bg_rgb.png` (25d) or `bg_frames/i` (dynamic).

**Person layer.** Plane `nᵀX_0 = d`, `n = (0, 0, 1)ᵀ`. Homography from input to frame i:
`H_i = K_out (R_i + t_i nᵀ / d) K⁻¹`. Warp `restored.png` (`BORDER_REPLICATE`) and
`person_alpha.png` (`BORDER_CONSTANT`, 0) with `cv2.warpPerspective`, bilinear. Skip if alpha is all zero.

**Composite.** `frame = α·person + (1 − α)·background`, α = warped alpha / 255.

**Output.** `render_frames(photo_dir, cfg)` returns uint8 (N, H, W, 3) RGB pre-encode frames, without
the label. `run()` burns `m6.label_text` ("部分畫面為 AI 生成") into the bottom-right of every frame in
dynamic mode only (Pillow, font `m6.label_font`; if the font path is empty or missing, use Pillow's
default font and the English text "Partly AI-generated"), then encodes H.264 yuv420p, `cfg.fps`, crf
`m6.crf` (18). Always writes `camera.json` (effective camera settings) and `poses.npy`.

**Known limitations.** Objects in front of the person are flattened onto the person plane or the
background; several people at different depths share one plane.

### 5.7 Reminiscence album (not a pipeline module)

Purpose: the elder-facing use of the project. Carers and family open the album with an elder, watch
each photo "come alive", and use the prompt questions to start a conversation (reminiscence therapy).

- `src/album3d.py` (`T-19`, the only album since `T-22`), run with `uv run python -m src.album3d`
  after M1–M4 have run (default: the 8 USR photos; `--all` for every processed sample). Reads
  `samples/<id>/` (`original.png`, `source.json`, optional `album.json`, `config.yaml`) and
  `photos/<id>/` (`restored.png`, `depth.npy`, `K.json`, `person_alpha.png`, `bg_rgb.png`,
  `bg_depth.npy`). Writes `outputs/album-3d/` (gitignored). Writes nothing into `samples/` or `photos/`.
- One two-page spread per photo, split into two zones:
  - **Archive** (facts only): original still, title, year range, place, holding institution, credit
    line (author · license · url). No adjectives, no assumed feelings.
  - **Your story** (left blank): heading 「這段時光由您來說」. Web and print: ruled lines only, for a
    carer to write down what the elder says.
- **Still first.** Each page shows the still photo; the 3D view starts only when 「走進照片」 is
  tapped (the viewer decides whether the photo moves). Large text, high contrast.
- **No invented stories.** Captions come only from `source.json` / `album.json`. No first-person
  text, no invented names, events, or feelings.
- **Prompt questions, three levels** (2–3 per photo, open, no right answer; never quiz-style such as
  「這是哪裡？民國幾年？」):
  1. Senses / space: 「如果走進這張照片，您覺得會聽到什麼聲音、聞到什麼味道？」
  2. Era / daily life: 「以前在您住的地方，大家也是這樣去市場、搭車嗎？」
  3. Personal, elder chooses: 「看到這一幕，有沒有想到以前一件印象深刻的小事？想聊哪一段都可以。」
  Default set when `album.json` has none: the three examples above (`DEFAULT_QUESTIONS` in
  `src/album3d.py`).
- **Carer tip sheet 「陪伴 3 不」** on the album front page and on every print sheet:
  不糾正細節對錯；不強迫回答（沒興趣就換下一張）；不預設正面情緒（勾起思念或悲傷時先暫停）.
- AI disclosure: the 「AI 處理範圍」 toggle and legend show which pixels are original (person) and
  which background LaMa filled (see `T-20` below). The album plays no videos; dynamic videos keep
  their burned-in AI label in `outputs/videos/`.
- **Must open by double-clicking `index.html` (file://).** Plain HTML/CSS/JS, no server, no upload, no
  external scripts or fonts (fonts are bundled). Never use `fetch()` or XHR: browsers block it on
  file://. Card data goes into `outputs/album-3d/data.js` (`window.ALBUM3D = [...]`) and each 3D
  scene into `scenes/<id>.js`, loaded with `<script>` tags.
- `@media print`: one photo per A4 sheet (still + archive facts + source URL + questions + ruled
  lines + tip sheet).
- **Bilingual (`T-23`)**: Traditional Chinese (default, for elders) / English, switched by one
  「中文 / EN」 button (for CV course reviewers and teammates who do not read Chinese; `?lang=en` or the
  last choice, saved in `localStorage`). Photo facts and questions in English come from optional
  `samples/<id>/album.en.json` (`docs/interfaces.md`), resolved by `src/album3d.py` into `data.js`
  (`"en"` in each record); UI strings come from the static `src/album3d_assets/i18n.js`
  (`window.ALBUM_I18N`, no `fetch`). A4 worksheets print in the active language.
- Claims in the album and the write-up: say "faces never enter a generative model". Do **not** claim
  "fully offline / never touches the cloud" unless the whole pipeline has been run on a local CPU and
  that run is recorded in task notes. If every run of the entry's photos happened on the lab server,
  "no third-party cloud service" is true and may be said; a Colab run breaks it.
- Rendering: smoothed inverse-depth continuous background mesh and planar person quad in real time
  with hand-written WebGL 2 GLSL (OpenCV `K[R|t]` projection with interactive two-axis orbit, distinct
  from M6's offline depth-break-dropping z-buffer).
- Before the 12/19 final (P1, `T-20`):
  - "AI transparency view" toggle on each photo page that overlays `person_alpha` (original person
    pixels, untouched by generative models) and the M4 elliptical-dilated mask (`m4.dilate_px`,
    LaMa-inpainted background region) directly onto the still, computed client-side from the existing
    `scenes/<id>.js` person alpha so formal server-built scenes do not need rebuilding.
  - Distinct Traditional Chinese front-page card labels (factual scene descriptors in `album.json`
    `place`), clean `@media print` A4 worksheets (still + archive facts + source URL + questions +
    ruled lines + 「陪伴 3 不」), curated camera range without
    a user-facing range slider, centered floating desk dock with zero-shift mode switching (LaMa
    disclosure carried by the 「AI 處理範圍」 toggle and legend rather than a redundant 3D text
    block), viewport-fitted fixed-height two-page desktop book (preventing overflow and page-turn
    shift), and tactile vintage album mounts/tabletop styling (pure CSS/inline SVG, offline
    `file://`, never filtering photo pixels).

## 6. Evaluation (public data only)

**Exp 1, three versions** on the 10–15 public photos, same N and camera path:
(a) full-generative baseline: SVD img2vid on the whole `restored.png` (allowed because the photos are
public; this is the only place a person enters a generative model, see `AGENTS.md` rule 1);
(b) `25d`; (c) `dynamic`. If SVD cannot run, (a) is reported as not run.
- Face fidelity: ArcFace (insightface) cosine similarity of each frame's face vs the input face; mean/min.
- Person-region change: acceptance criterion 3 measure. Expected ≈ 0 for (b) and (c).
- Stability: RAFT warping error between consecutive frames.

**Exp 2, aging vs depth:** NYU Depth V2 test split. Conditions: clean vs aged (grayscale/sepia,
contrast fade, grain, blur, scratch overlay, JPEG; fixed seed). Models: Depth Pro, Depth Anything V2.
Metrics: AbsRel, δ<1.25 (median-scaled for the relative model). Ablation: one aging type at a time.

## 7. Acceptance criteria (MVP)

1. `uv run python run.py --photo golden --mode 25d` produces `photos/golden/out_25d.mp4` with no manual step.
2. `uv run pytest` passes: every intermediate file matches `docs/interfaces.md`.
3. Person-region test on golden, forward warp only: for each frame i, `P_i = warp(restored.png, H_i)`,
   `A_i = warp(person_alpha, H_i)`, core = (`A_i >= 250`) eroded by `eval.core_erode_px` (5).
   Mean absolute difference over all 3 channels, in 0–255 units, between `render_frames()[i]` and
   `P_i` inside the core < `eval.person_diff_threshold` (3). Skipped if golden has no person.
4. At least 6 (target 10–15) public photos have `out_25d.mp4` by 2026-12-02 night.
5. Git tracks no file under `photos/`, `outputs/`, `weights/`, and no `*.mp4`, `*.pt`, `*.pth`,
   `*.ckpt`, `*.safetensors`, `*.onnx`.

## 8. Open questions
- Course final report format / submission details (presentation confirmed for 2026-12-16).
- SVD license (Stability AI Community License) vs the competition's IP-transfer clause: **resolved by
  scope** (2026-12-10) — SVD is not used in the product pipeline or USR entry; it is used only in
  `eval/` for the CV course Exp 1(a) baseline on public photos (`T-17`).
- ultralytics (YOLOv8-seg, SAM 2 wrapper) is AGPL-3.0: checked in T-16; no source code was attached to
  the 12/04 entry (see T-16 notes).
- Lab GPU server details: GPU model, driver and weight downloads are confirmed (see section 2 and T-04 notes).
