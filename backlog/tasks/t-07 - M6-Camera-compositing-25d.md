---
id: T-07
title: M6 Camera + compositing (25d)
status: Done
assignee:
  - '@MarginalpersonQQ'
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-12-01T14:32:01Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-06
references:
  - docs/spec.md
priority: high
ordinal: 7000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Core CV part: K_out, camera paths, background mesh with z-buffer, person plane homography H_i, composite, encode. See docs/spec.md M6.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 photos/golden/out_25d.mp4 is produced by one command
- [x] #2 Acceptance criteria 1 and 3 in docs/spec.md section 7 pass
- [x] #3 K[R|t], back-projection and homography are plain NumPy/OpenCV
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Fake inputs in photos/golden/ only (not committed): hand-drawn person_alpha (feathered polygon), bg_rgb = restored.png, bg_depth = depth.npy
2. src/m6_camera.py: K_out, reference depth d, camera paths (dolly_in, pan_lr, orbit_small), poses.npy + camera.json
3. Background: stride-2 mesh back-projected with K^-1, drop triangles with depth ratio > depth_break_ratio, project with K_out[R|t], numba z-buffer raster writes source coords, cv2.remap texture, cv2.inpaint holes
4. Person: H_i = K_out (R_i + t_i n^T/d) K^-1, warpPerspective restored.png + alpha, composite
5. render_frames() first; pass spec section 7 criterion 3 on golden (dolly_in, pan_lr)
6. run(): label in dynamic mode only (English fallback when no font), H.264 yuv420p via imageio-ffmpeg
7. tests/test_m6.py
8. AC1/AC2 stay open until T-05/T-06 land; rerun full pipeline then
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01 (@MarginalpersonQQ, lab server, CPU only):
- src/m6_camera.py implemented per spec M6: K_out (focal x zoom_factor), d = person median depth (else p20 clipped [1,10]), paths dolly_in / pan_lr / orbit_small, poses.npy (float32 N,4,4) + camera.json (with d_ref).
- Background: stride-2 grid back-projected with K^-1 from bg_depth, triangles with max/min depth > depth_break_ratio dropped, projected with K_out[R|t] (NumPy), numba z-buffer rasterizer stores 1/z and perspective-correct source coords per output pixel, texture sampled with cv2.remap (so dynamic mode only swaps the texture), holes filled with cv2.inpaint Telea r=3.
- Person: H_i = K_out (R_i + t_i n^T/d) K^-1, cv2.warpPerspective bilinear (restored BORDER_REPLICATE, alpha BORDER_CONSTANT 0), composite a*P + (1-a)*bg (exactly P where alpha = 255). person_homographies() exposed for tests/eval.
- run(): label only in dynamic mode (Pillow; empty/missing m6.label_font -> default font + "Partly AI-generated"), H.264 yuv420p crf 18 via imageio-ffmpeg (macro_block_size=1 so 1536x1000 is not resized).
- FAKE INPUTS (not committed, photos/golden/ only): person_alpha.png = hand-drawn polygon around the woman, Gaussian feather ~4 px; bg_rgb.png = restored.png; bg_depth.npy = depth.npy. Because bg_rgb still contains the person, a faint ghost of her head shows behind her on pan frames; expected to disappear with real M4 output. Delete these files before running real M3/M4.
- Golden with fake inputs: d = 7.57 m, A = 0.227 m. Spec 7 criterion 3: max mean person-core diff = 0.0000 for dolly_in, pan_lr and orbit_small. Render 25 frames 1536x1000: 3.5-4.9 s; run() incl. encode 5.3 s. Max hole fraction before inpaint: dolly 1.0 %, pan 2.7 %, orbit 2.6 %. Visible stretch at cart edges where triangles under the 1.15 ratio span a depth edge; revisit depth_break_ratio with real M4 output.
- Outputs (not in git): photos/golden/out_25d.mp4 (dolly_in), outputs/m6_preview/golden_dolly_in_fake.mp4, outputs/m6_preview/golden_pan_lr_fake.mp4.
- tests/test_m6.py (25 tests): poses per path, homography vs K_out(RX+t) projection, mesh of a plane == homography (map error < 1e-3 px), z-buffer nearest wins, composite, label placement/fallback, run() outputs incl. dynamic, golden criterion 3 for dolly_in and pan_lr. uv run pytest -q: 91 passed.
- AC3 checked: geometry is plain NumPy (+ OpenCV resampling), numba only in the raster loop.
- AC1/AC2 NOT checked: spec 7 criterion 1 needs the full run.py --mode 25d without manual steps, blocked by T-05 (M3) and T-06 (M4). Only `run.py --photo golden --only m6` on fake inputs is verified. When M3/M4 land: delete the fake files, run the full pipeline, rerun test_golden_person_region_unchanged, then tick AC1/AC2 and mark Done.
- Label font: Noto Sans TC not downloaded yet (12/04 entry is 25d only); English fallback tested.

2026-12-01 (@MarginalpersonQQ): real M3/M4 landed (PR #8). Branch rebased on main (86c1b4f). Fake inputs deleted from photos/golden/.
- `CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 uv run python run.py --photo golden --mode 25d` runs M1->M2->M3->M4->M6 with no manual step and writes photos/golden/out_25d.mp4 (h264, yuv420p, 1536x1000, 8 fps, 25 frames) -> AC1, spec 7 criterion 1. RTX 2080 Ti: m1 0.1 s, m2 14.4 s, m3 32.8 s (first run incl. yolov8x-seg.pt + sam2_b.pt download), m4 20.3 s (incl. big-lama.pt download), m6 4.2 s (CPU).
- Real person_alpha: 3 people (woman, vendor behind the cart, man inside the shop), all on one plane; d_ref = 7.70 m. LaMa removed all three cleanly; the person ghost seen with fake inputs is gone.
- Spec 7 criterion 3 with real inputs: max mean person-core diff = 0.0000 for dolly_in and pan_lr (tests/test_m6.py::test_golden_person_region_unchanged passes) -> AC2. Max hole fraction before inpaint: dolly 0.92 %, pan 2.32 %. Cart-edge stretching is mild with the real bg_depth; depth_break_ratio kept at 1.15.
- uv run pytest -q: 100 passed.
- Previews (not in git): outputs/m6_preview/golden_dolly_in.mp4, outputs/m6_preview/golden_pan_lr.mp4.
- Still open (not an AC): Traditional Chinese label font for dynamic mode (T-10); English fallback works.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T07:24:59Z

---

2026-11-30: 12/04 entry uses dolly_in and pan_lr only; orbit_small optional after submission.

---

created: 2026-11-30T08:45:03Z

---

How to start: M6 is CPU (NumPy + numba), no GPU needed. Encode with imageio_ffmpeg.write_frames(path, (W, H), fps=cfg['fps'], codec='libx264', pix_fmt_out='yuv420p', output_params=['-crf', str(cfg['m6']['crf'])]); call .send(None) first, then .send(frame.tobytes()) per RGB uint8 frame, then .close(). Label font: download Noto Sans TC (OFL) into weights/fonts/ (gitignored) and set m6.label_font in your local config; empty falls back to the English label. Build render_frames() first and test acceptance criterion 3 on it before encoding.

---

created: 2026-11-30T08:58:53Z

---

Needs samples/golden/ from T-02 before you can run or test this module.

---

created: 2026-11-30T09:23:20Z

---

2026-11-30: samples/golden/ is on main once PR #3 merges; the 'needs golden' note above no longer applies.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
M6 implemented in src/m6_camera.py per docs/spec.md M6: K_out, reference depth, dolly_in/pan_lr/orbit_small poses (poses.npy, camera.json), background mesh back-projected with K^-1 and projected with K_out[R|t] through a numba z-buffer (perspective-correct source coords, cv2.remap texture, Telea hole fill), person layer warped by H_i = K_out (R_i + t_i n^T/d) K^-1, AI label in dynamic mode only, H.264 yuv420p encode. Verified end to end on golden with real M3/M4: run.py --photo golden --mode 25d writes out_25d.mp4 with no manual step; spec 7 criterion 3 max person-core diff 0.0000 (dolly_in, pan_lr); M6 4.2 s on CPU. tests/test_m6.py (25 tests), uv run pytest -q: 100 passed. Follow-up: Traditional Chinese label font for dynamic mode (T-10).
<!-- SECTION:FINAL_SUMMARY:END -->
