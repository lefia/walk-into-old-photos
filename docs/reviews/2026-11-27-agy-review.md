# Cross-Document Review (2026-11-27)

Reviewed files: `AGENTS.md`, `README.md`, `TASKS.md`, `docs/spec.md`, `docs/interfaces.md`, `docs/decisions.md`, `tests/README.md` (with `docs/revision-plan.md` used as background only).

## Summary

- **High:** 4 findings
- **Medium:** 8 findings
- **Low:** 7 findings

---

## High-Severity Findings

### H1. Exp 1(a) ("SVD on the whole `restored.png`") violates Hard Rule 1 ("Person pixels never enter a generative model")

- **Severity:** high
- **Files and lines:** `AGENTS.md:10-11, 24-27`; `docs/spec.md:9, 171-174`; `docs/interfaces.md:46-58`; `docs/decisions.md:25`
- **Conflict:** `AGENTS.md:24-26` establishes an unconditional hard rule: *"Person pixels never enter a generative model... Never pass a frame containing the person to SVD or any other image/video generator."* Yet `docs/spec.md:171-173` defines Exp 1(a) on the 6–15 elder photo set as *"full-generative baseline: SVD on the whole `restored.png`"* (which contains the elder's face). In addition, `consent.json` (`docs/interfaces.md:46-58`) has no field granting consent to feed an elder's face into SVD for an evaluation baseline.
- **Suggested fix:** Reconcile `AGENTS.md` Hard Rule 1 and `docs/spec.md:173`: either restrict Exp 1(a) to public/synthetic photos (or photos with an explicit opt-in consent flag added to `consent.json` via the interface-change process) run strictly on local/team GPU for metrics only and never shown in the book or competition entry, and state that narrow evaluation exception explicitly in `AGENTS.md`.

### H2. `m5.method: procedural` (the default and 11/28 deliverable) requires per-region user directions with no file or config key in `docs/interfaces.md`

- **Severity:** high
- **Files and lines:** `docs/spec.md:95-96`; `docs/interfaces.md:31, 85, 109-115`; `TASKS.md:12, 20`
- **Conflict:** `m5.method: procedural` is the default (`docs/interfaces.md:110`) and due by 2026-11-28 (`TASKS.md:12, 20`). `docs/spec.md:95-96` requires: *"user gives a direction per mask region; frames by `cv2.remap` along a constant flow, two phases cross-faded for a seamless loop."* However, `docs/interfaces.md` defines no file for region directions, `motion_mask.png` (`docs/interfaces.md:31`) is binary (`0 or 255`, carrying no region IDs), and `configs/default.yaml` (`docs/interfaces.md:109-115`) has no keys for procedural flow direction, speed, or phase cross-fade—while line 85 forbids modules from reading undocumented keys.
- **Suggested fix:** Propose an interface change in `TASKS.md` and add the procedural flow contract to `docs/interfaces.md` and `docs/decisions.md`: either define a single per-photo vector/speed in `configs/default.yaml` (`m5.procedural_flow_px: [dx, dy]`) for MVP, or define an optional `motion_flow.json` (plus labeled region values in `motion_mask.png` or polygon/component mapping).

### H3. `camera.json` "unless hand-placed" cannot be distinguished from M6-generated `camera.json` on re-runs and can conflict with M5's `cfg["frames"]`

- **Severity:** high
- **Files and lines:** `docs/interfaces.md:32-33, 80-81, 89-90, 116-120`; `docs/spec.md:148`
- **Conflict:** `docs/interfaces.md:33` and `docs/spec.md:148` say M6 writes `camera.json` from `cfg["camera"]`, `cfg["frames"]`, and `cfg["fps"]`, *"if the photo dir already has a hand-placed `camera.json`, M6 uses it instead."* Unlike `K.json` (`docs/interfaces.md:27`), which includes `"source": "depthpro"|"fov55"|"manual"`, `camera.json` has no `"source"` field. On any subsequent run of M6 after updating `configs/default.yaml` or `photos/<id>/config.yaml`, `camera.json` already exists from the first run, so M6 cannot tell it was auto-generated and will silently ignore the updated config. Furthermore, if a hand-placed `camera.json` overrides `"frames"`, M5 (`docs/interfaces.md:32`) still generates `cfg["frames"]` images in `bg_frames/`, causing a frame-count mismatch in `dynamic` mode.
- **Suggested fix:** Remove the duplicate hand-placed `camera.json` override mechanism and use `photos/<id>/config.yaml` (`docs/interfaces.md:80-81`) as the single per-photo override (so M6 always overwrites `camera.json` from merged `cfg`), **or** add `"source": "config"|"manual"` to `camera.json` and enforce `camera.json["frames"] == cfg["frames"]` in `run.py`/M5/M6.

### H4. `samples/golden/` pre-commits `motion_mask.png`, whose `(H, W)` and non-overlap with `dilated_person_mask` depend on M1 and M3 outputs

- **Severity:** high
- **Files and lines:** `docs/interfaces.md:8-10, 12-13, 25, 31`; `TASKS.md:19-20`; `tests/README.md:6, 8`
- **Conflict:** `docs/interfaces.md:8-9` commits `motion_mask.png` inside `samples/golden/` as a public input (due 2026-11-27, `TASKS.md:19`, before M1 and M3 run). Yet `docs/interfaces.md:12-13, 25, 31` requires `motion_mask.png` to match `restored.png`'s `(H, W)` (long side ≤ 1536, multiples of 8, written by M1) and not overlap `dilated_person_mask` (from M3's `person_alpha.png`). If `samples/golden/original.png` is not already ≤ 1536 px with both sides multiples of 8, a pre-committed `motion_mask.png` drawn on `original.png` will have `(h, w) != (H, W)` and fail contract tests (`tests/README.md:6`).
- **Suggested fix:** Require `samples/golden/original.png` to already satisfy `max(h, w) <= 1536` and `h % 8 == w % 8 == 0` so M1 preserves `(H, W) == (h, w)`, and note that `samples/golden/motion_mask.png` must be verified against `dilated_person_mask` once M3 runs (or generated/committed after M1+M3 produce the first golden masks).

---

## Medium-Severity Findings

### M1. Unit/scale ambiguity in `eval.person_diff_threshold` and `eval.person_diff_threshold_h264` (`3` vs `3/255`, `8` vs `8/255`) and undefined channel aggregation

- **Severity:** medium
- **Files and lines:** `docs/interfaces.md:127-129`; `docs/spec.md:195-197`; `tests/README.md:12`
- **Conflict:** `docs/interfaces.md:128-129` stores integer thresholds `person_diff_threshold: 3` and `person_diff_threshold_h264: 8` with comments `# /255, mean abs diff`, while `docs/spec.md:196-197` writes `< eval.person_diff_threshold (3/255)` and `< eval.person_diff_threshold_h264 (8/255)`. Comparing `[0, 1]`-normalized frames directly to `3` would always pass (255× too loose), whereas putting `0.01176` in YAML would break `[0, 255]` comparisons. It is also unspecified whether "mean abs diff" averages over `(masked pixels × 3 channels)` or sums L1 across RGB channels per pixel (a 3× difference).
- **Suggested fix:** State explicitly in both `docs/interfaces.md` and `docs/spec.md` that the config values are in **0–255 intensity units** (equivalent to `3/255` and `8/255` on `[0, 1]`) and specify the exact expression: `np.abs(frame[core].astype(np.float32) - P_i[core].astype(np.float32)).mean() < cfg["eval"]["person_diff_threshold"]`.

### M2. M2 fallback disparity normalization divides by `(p98 - p2)` without a zero guard

- **Severity:** medium
- **Files and lines:** `docs/spec.md:68-71`; `docs/decisions.md:12`; `docs/interfaces.md:26`
- **Conflict:** `docs/decisions.md:12` states that the percentile inverse-depth mapping *"Removes ... the negative-depth / divide-by-zero cases of the old `1/(a·disp+b)` fit."* However, `docs/spec.md:69` computes `s = clip((disp - p2) / (p98 - p2), 0, 1)` with no guard when `p98 == p2` (a flat/degenerate disparity map), producing `0 / 0 = NaN` and violating `depth > 0` (`docs/interfaces.md:26`).
- **Suggested fix:** Add a guard in `docs/spec.md:69`: if `p98 - p2 < 1e-6`, set `s = 0.5` (or divide by `max(p98 - p2, 1e-6)`).

### M3. Undefined terms in M6 camera math (`smoothstep`, `R_y(θ)` sign, centroid `P`) and inconsistent "no person" conditions

- **Severity:** medium
- **Files and lines:** `docs/spec.md:118-127, 137-141`; `docs/interfaces.md:28, 34`
- **Conflict:**
  1. `smoothstep` (`docs/spec.md:123`) is undefined (standard cubic `3t^2 - 2t^3` vs quintic `6t^5 - 15t^4 + 10t^3`), and `i / (N-1)` divides by zero if `N == 1`.
  2. `R_y(θ)` (`docs/spec.md:127`) has no explicit matrix definition; under OpenCV `+Y` down, an implementer could invert the sign of `sin(θ)` and flip the orbit direction relative to `poses.npy` tests.
  3. Person 3D centroid `P` (`docs/spec.md:125-126`, *"back-projected mean of person pixels at their depth"*) is ambiguous between `mean(depth[y, x] * K^{-1} [x, y, 1]^T)` vs back-projecting `(x̄, ȳ)` at median depth `d`, and does not state which mask defines "person pixels" (`person_alpha >= 128` vs `> 0`).
  4. "No person" is defined inconsistently: `docs/spec.md:118` computes `d = median(depth[person_alpha >= 128])`, whereas `docs/spec.md:141` skips the person layer only *"If `person_alpha` is all zero."* If `person_alpha` has non-zero pixels all `< 128`, `d` is `NaN` while the person layer still executes `H_i = K_out (R_i + t_i n^T / d) K^{-1}`.
- **Suggested fix:** Define `smoothstep(t) = 3t^2 - 2t^3` (requiring `N >= 2`), write out `R_y(θ) = [[cos θ, 0, sin θ], [0, 1, 0], [-sin θ, 0, cos θ]]`, specify `P` as the 3D mean of back-projected points over `person_alpha >= 128`, and unify the "no person" check across lines 118, 126, and 141 as `not np.any(person_alpha >= 128)`.

### M4. Forward-warp test 3 (`A_i == 255`) is brittle with M3 guided filtering, omits warp/erode details, and leaves `render_frames()` vs AI-label behavior unspecified

- **Severity:** medium
- **Files and lines:** `docs/spec.md:80, 140-141, 145-148, 176-178, 193-198`; `docs/interfaces.md:72-73, 104-106, 125-126, 130`; `tests/README.md:10-12`
- **Conflict:**
  1. `docs/spec.md:80` allows M3 to output `person_alpha.png` via *"guided filter or `m3.feather_px` feather"* (with no config key choosing between them). Guided filtering on textured RGB interiors commonly lowers interior alpha values from `255` to `253–254`, which can make `(A_i == 255)` eroded by 5 px empty or sparse. `docs/spec.md:194-195` also omits `cv2.warpPerspective` `borderMode`/interpolation flags, erosion kernel shape/size (`5×5` vs radius-5 `11×11` ellipse), and behavior when the core mask is empty.
  2. `docs/spec.md:145-148` does not state whether `render_frames()` returns frames *before* or *after* burning `"部分畫面為 AI 生成"` in `dynamic` mode. `docs/spec.md:177-178` excludes *"pixels under the burned-in AI label"* in Exp 1(c), yet neither `spec.md` nor `interfaces.md` specifies the label's position, size, or bounding box—and `m6.label_font` defaults to `""` (`docs/interfaces.md:126`) with no documented error or fallback behavior.
- **Suggested fix:** Specify exact test warp/erosion parameters (`INTER_LINEAR`, `BORDER_REPLICATE` for `P_i`, `BORDER_CONSTANT=0` for `A_i`, elliptical kernel of radius `core_erode_px`), require M3 to keep interior alpha at `255` (feather only near the mask boundary) or check a non-empty core assertion, clarify that `render_frames()` returns pre-label frames while `run()` burns the label onto `out_dynamic.mp4` in a documented corner/box, and specify that `m6.label_font == ""` raises an error in `dynamic` mode.

### M5. `consent.json` example for `"golden"` sets `"public_showcase": false`, contradicting the repo rule; `AGENTS.md` omits the `deceased_in_photo` guard

- **Severity:** medium
- **Files and lines:** `docs/interfaces.md:8, 48, 55, 62-64`; `AGENTS.md:26-27, 36`; `docs/spec.md:47-48, 59-60`; `tests/README.md:13`
- **Conflict:**
  1. `docs/interfaces.md:48, 55` shows `"photo_id": "golden"` with `"public_showcase": false`, directly contradicting line 62 (*"`public_showcase: false` → never used in slides, competition entry, or the repo"*) since `samples/golden/` is committed to the repo (`AGENTS.md:36`, `docs/interfaces.md:8`).
  2. `AGENTS.md:26-27` (Hard Rule 1) allows face restoration whenever `consent.json` says `face_restore: true`, omitting the `deceased_in_photo: true` override in `docs/interfaces.md:63-64` (which requires `m1.face_restore_reviewed: true` in per-photo `config.yaml`).
  3. `tests/README.md:13` checks `process: false` and disallowed `modes`, but omits the missing-`consent.json` refusal (`docs/spec.md:47-48`, `docs/interfaces.md:23`), and no document states how `M7.build_book()` handles `process: false` or `public_showcase: false`.
- **Suggested fix:** Set `"public_showcase": true` in the `"golden"` example (or use `"photo_id": "example_01"`), add the `deceased_in_photo` / `m1.face_restore_reviewed` condition to `AGENTS.md:27`, add missing `consent.json` to `tests/README.md:13`, and document `consent.json` filtering in `build_book()`.

### M6. Missing contract definitions for `m1.scratch_inpaint` manual mask and `src/common/io.py` (`append_meta`, `load`/`save`) signatures

- **Severity:** medium
- **Files and lines:** `docs/spec.md:39-40, 52-53, 166-167`; `docs/interfaces.md:14, 20-39, 66-78, 95`; `AGENTS.md:67, 85`
- **Conflict:**
  1. `docs/spec.md:52-53` and `docs/interfaces.md:95` define `m1.scratch_inpaint` on *"a manual scratch mask,"* but `docs/interfaces.md:20-39` specifies no filename, shape (`(h, w)` vs `(H, W)`), or dtype for that mask.
  2. Every module must use `src/common/io.py` for image/depth I/O and `append_meta()` for `meta.json` (`AGENTS.md:67, 85`; `docs/spec.md:40, 166-167`; `docs/interfaces.md:14, 39`), yet `docs/interfaces.md:66-78` lists no signatures for `src/common/io.py`, nor the exact value formats for `meta.json` fields (`"module"`, `"seed"` when seedless, `"timestamp"` ISO-8601 vs Unix time).
- **Suggested fix:** Add the optional scratch mask file row (e.g., `scratch_mask.png`, `uint8 (h, w)`, `0 or 255`) to `docs/interfaces.md` (or defer `scratch_inpaint` to P2), and document `src/common/io.py` function signatures and `meta.json` field types in `docs/interfaces.md`.

### M7. `tests/README.md` git-tracking check omits `outputs/` (which stores copied elder photos and videos)

- **Severity:** medium
- **Files and lines:** `tests/README.md:14`; `AGENTS.md:33-34`; `docs/interfaces.md:41-42`; `docs/spec.md:201`
- **Conflict:** `AGENTS.md:34` and `docs/interfaces.md:41-42` note that `outputs/` is gitignored and `outputs/book/media/` contains copied elder photos and videos. However, `tests/README.md:14` only verifies that *"no file under `photos/`, `weights/`, or matching `*.pth|*.safetensors|*.m4a` is tracked by git,"* omitting `outputs/` (as well as `*.mp4`, `*.pt`, `*.ckpt`).
- **Suggested fix:** Update `tests/README.md:14` to also assert that no file under `outputs/` (or matching `*.mp4|*.pt|*.ckpt`) is tracked by git.

### M8. M1 MVP deadline (`12/03`) and M0 data deadline (`12/02 night`) conflict with pipeline gates; Exp 3 has no owner

- **Severity:** medium
- **Files and lines:** `docs/spec.md:16-22, 52, 186-187, 199-200`; `TASKS.md:9-13, 20-25`
- **Conflict:**
  1. `docs/spec.md:52` gives M1 MVP a deadline of **`by 12/03`**, conflicting with `TASKS.md:20` (all modules write to `photos/golden/` by **11/28**), `TASKS.md:21` (end-to-end `25d` by **11/29**), `docs/spec.md:16` / `TASKS.md:22` (6–15 photos processed by **12/02 night**), and `docs/spec.md:18` / `TASKS.md:23` (**12/03** code freeze).
  2. `TASKS.md:9` sets M0 raw photo, consent, recording, and `story.txt` delivery to **`By 12/02 night`**, the exact same deadline as finished 2.5D videos and memory book pages (`TASKS.md:22`, `docs/spec.md:16-17`), leaving no processing window for M1–M7.
  3. `docs/spec.md:20, 186-187` and `TASKS.md:25` schedule **Experiments 1–3** for `12/05–12/10`, but `TASKS.md:13` only assigns Lonappan `Exp 1–2` (and he does not read Chinese per `AGENTS.md:94`). **Exp 3** (and P2 **Gradio demo UI**, `docs/spec.md:22`) have no owner in `TASKS.md`.
- **Suggested fix:** Change `docs/spec.md:52` from `by 12/03` to `by 11/28 (golden) / 11/29 (integration)`; move M0 raw photo handover earlier (e.g., 12/01 night) in `TASKS.md:9`; and assign explicit owners in `TASKS.md` for Exp 3 and the P2 Gradio UI.

---

## Low-Severity Findings

### L1. "One entry function" per module conflicts with M6 (`render_frames`) and M7 (`build_book`)

- **Severity:** low
- **Files and lines:** `AGENTS.md:37, 51, 79`; `docs/spec.md:38, 145, 157`; `docs/interfaces.md:68-78`
- **Conflict:** `AGENTS.md:37` states *"Each module is one file `src/mX_*.py` with one entry function,"* and `docs/spec.md:38` lists only `run(photo_dir, cfg)`. Yet `docs/interfaces.md:72-77` defines second public entry points for M6 (`render_frames`) and M7 (`build_book`).
- **Suggested fix:** Reword `AGENTS.md:37` and `docs/spec.md:38` to *"one `run()` entry function (plus `render_frames()` in M6 and `build_book()` in M7)."*

### L2. `docs/interfaces.md` image convention says "RGB" for all per-pixel images despite single-channel masks

- **Severity:** low
- **Files and lines:** `docs/interfaces.md:12-13, 28, 31`
- **Conflict:** Line 12 states *"Image conventions: RGB, uint8, PNG, same H×W as `restored.png` for every per-pixel file (except `original.png`),"* whereas `person_alpha.png` (line 28) and `motion_mask.png` (line 31) are 1-channel `uint8 (H, W)` grayscale PNGs.
- **Suggested fix:** Specify *"Color images: RGB `uint8 (H, W, 3)` PNG; masks/alphas: grayscale `uint8 (H, W)` PNG."*

### L3. `K.json["source"]` only allows `"fov55"` even though `m2.fov_deg` is configurable, and `m2.model: planes` omits `K.json` and band-split rules

- **Severity:** low
- **Files and lines:** `docs/interfaces.md:27, 99, 102-103`; `docs/spec.md:72-74`
- **Conflict:** `K.json["source"]` is restricted to `"depthpro"|"fov55"|"manual"`, which mismatches if `m2.fov_deg` is overridden to a value other than `55`. Also, `docs/spec.md:73-74` does not state how `m2.model: planes` writes `K.json` or how image height is partitioned into *"three horizontal bands (bottom / middle / top)."*
- **Suggested fix:** Rename `"fov55"` to `"fov"` (or document `"fov55"` as the fixed tag for `m2.fov_deg`), and specify equal-third horizontal bands and `m2.fov_deg` intrinsics for `m2.model: planes`.

### L4. Interface-change process omits updating `configs/default.yaml` and `tests/` in the same change

- **Severity:** low
- **Files and lines:** `AGENTS.md:28-32, 38-40`; `docs/interfaces.md:4-6, 85`; `TASKS.md:39-41`; `docs/decisions.md:7`
- **Conflict:** Hard Rule 2 (`AGENTS.md:30-31`), `docs/interfaces.md:5-6`, and `TASKS.md:40-41` instruct updating `docs/interfaces.md` and `docs/decisions.md` in the same change after Lefia's approval, without requiring `configs/default.yaml` or `tests/` to be updated alongside them when config keys or file contracts change.
- **Suggested fix:** Add *"and `configs/default.yaml` / `tests/` when affected"* to the update step in `AGENTS.md:31`, `docs/interfaces.md:6`, and `TASKS.md:40-41`.

### L5. `m5.svd_max_size: [1024, 576]` has undocumented axis order and penalizes portrait photos

- **Severity:** low
- **Files and lines:** `docs/interfaces.md:12-13, 114`; `docs/spec.md:98-100`
- **Conflict:** `docs/interfaces.md` uses `(H, W)` everywhere for shapes, but `m5.svd_max_size: [1024, 576]` is implicitly `[W, H]`. Fitting a portrait photo strictly inside `1024×576` caps height at `576` (shrinking width to ~`384`) rather than `576×1024`.
- **Suggested fix:** Document `svd_max_size` as `[max_long_side, max_short_side]` (or `[W, H]` with orientation-aware swap for portrait images), rounded to multiples of 64.

### L6. `camera.zoom_factor = 1.06` does not fully cover `pan_lr` (`0.03`) or `orbit_small` (`0.035 rad`) at `fov_deg = 55°`

- **Severity:** low
- **Files and lines:** `docs/spec.md:113-116, 120-127, 134-135`; `docs/interfaces.md:102, 118-120`
- **Conflict:** At `fov_deg = 55°`, `zoom_factor = 1.06` provides a normalized horizontal border margin of `(1 - 1/1.06) * tan(27.5°) ≈ 0.0295`. That is slightly less than `pan_lr`'s normalized shift at `d_ref` (`0.03`, and larger for foreground background regions closer than `d_ref`) and `orbit_small`'s background angular shift (`tan(0.035) ≈ 0.035`). While Telea inpainting (`docs/spec.md:134-135`) prevents black borders, small outer strips will still require inpainting (and wider margins are needed for narrower FOVs).
- **Suggested fix:** Note in `docs/spec.md:114-116` that `zoom_factor = 1.06` minimizes rather than strictly eliminates edge inpainting (or raise the default to `1.08–1.10`).

### L7. Minor wording drifts across docs

- **Severity:** low
- **Files and lines:** `docs/spec.md:16, 55, 171-173`; `docs/decisions.md:14, 18, 20`; `AGENTS.md:58`; `TASKS.md:22`
- **Conflict:**
  1. `docs/spec.md:171-173` says *"same camera path for all versions"* in Exp 1, but version (a) (SVD on `restored.png`) has no camera-path control.
  2. `docs/spec.md:55` says M1's bottom/right crop *"keeps `cx, cy` consistent"*; since M2 runs after M1, the actual benefit is preventing a downstream M6 crop from shifting `K.json` (accurately stated in `docs/decisions.md:14`).
  3. `docs/decisions.md:20` says *"SVD takes no mask; generating then masking guarantees the person region is untouched,"* omitting that SVD runs on `bg_rgb.png` (person already removed by M4, `docs/spec.md:97`), which could be misread as conflicting with Hard Rule 1.
  4. `AGENTS.md:58` describes `run.py` as chaining `M1..M7`, whereas `docs/spec.md:16` defines the 2.5D pipeline as `M1→M2→M3→M4→M6` (M7 `build_book` is run separately via `--build-book`).
  5. `docs/decisions.md:18` places the 2–3 dynamic showcase photos *"before 12/4,"* whereas `docs/spec.md:19` and `TASKS.md:22` set the cut-off at `2026-12-02 night` (with code freeze `12/03`).
- **Suggested fix:** Tighten these five lines to match the canonical wording in `docs/spec.md` and `docs/interfaces.md`.

---

## Checked & Consistent

- **M6 core homography and pose algebra:** OpenCV right-handed axes (`+X` right, `+Y` down, `+Z` forward), camera-from-world `X_i = R_i X_0 + t_i` (`t_z = -dz` for forward motion), plane `n^T X_0 = d` with `n = (0, 0, 1)^T` and `d > 0`, `K_out` focal scaling, `H_i = K_out (R_i + t_i n^T / d) K^{-1}`, `H_0 = K_out K^{-1}`, and `orbit_small`'s `t_i = (I - R_i) P` are mathematically sound and consistent across `docs/spec.md`, `docs/interfaces.md`, and `docs/decisions.md`.
- **Forward-warp acceptance test convention:** `docs/spec.md:193-198`, `docs/decisions.md:8`, `tests/README.md:10-12`, and `TASKS.md:13` all agree on the forward-warp test (no stale `H_i^{-1}` references remain).
- **Golden path split & book output path:** `samples/golden/` (committed public inputs) vs `photos/golden/` (gitignored run outputs) and `outputs/book/index.html` + `outputs/book/media/` are consistent across all reviewed docs.
- **Aligned thresholds and constants:** `m4.dilate_px = 15`, `eval.core_erode_px = 5`, `m6.depth_break_ratio = 1.15`, M1 `1536 px` cap/ESRGAN cutoff, `25` frames at `8` fps, M2 `[1.5, 15]` m fallback range, and `bg_depth >= depth` inside `person_alpha >= 128` match across all docs.
- **AI-label responsibility split:** M6 burns `"部分畫面為 AI 生成"` into `out_dynamic.mp4` and M7 displays the AI-use statement on `outputs/book/index.html` consistently across `AGENTS.md`, `docs/spec.md`, and `docs/interfaces.md`.
- **Interface-change governance & calendar dates:** Propose in `TASKS.md` → Lefia approves → update `docs/interfaces.md` + `docs/decisions.md` is consistent across all four governing docs, and all 2026 weekday labels in `TASKS.md` are accurate.
