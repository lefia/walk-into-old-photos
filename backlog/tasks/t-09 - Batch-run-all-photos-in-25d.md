---
id: T-09
title: 'Batch run: all photos in 25d'
status: Done
assignee:
  - '@MarginalpersonQQ'
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-12-01T15:55:20Z'
labels:
  - run
milestone: m-1
dependencies:
  - T-07
  - T-02
priority: high
ordinal: 9000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Run the 25d pipeline on every sample, collect videos, list photos that look bad and why.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 outputs/videos/<id>_25d.mp4 exists for at least 6 (target 10-15) photos
- [x] #2 Bad results are listed in the task notes with the reason
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. samples/taroko-gorge/config.yaml and samples/market-entrance/config.yaml: m2.model depth_anything_v2 (Depth Pro fails on these, see T-04)
2. uv run python run.py --all --mode 25d on the lab server (GPU 0), default camera dolly_in
3. Review every photo: depth preview, M3 mask overlay, M4 background, first/last frame + person crop, person-region diff, hole fraction (review images in outputs/t09_review/, not in git)
4. List bad results with reasons and suggestions in the notes
5. uv run pytest -q, tick AC
No module or default-config tuning in this task.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01 (@MarginalpersonQQ, lab server, RTX 2080 Ti for M2-M4, M6 on CPU), main 52dec35:
- Added samples/taroko-gorge/config.yaml and samples/market-entrance/config.yaml with m2.model: depth_anything_v2 (Depth Pro gave flat 2.4-2.5 m / swapped near-far depth on these two, see T-04).
- `CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 uv run python run.py --all --mode 25d`: 11/11 ok in 192 s (about 10-22 s per photo with weights cached). Camera = default dolly_in.
- outputs/videos/<id>_25d.mp4 for all 11 photos (h264, yuv420p, 1536 wide, 8 fps, 25 frames) -> AC1 (target 10-15 met).
- Spec 7 criterion 3 (person-core diff) on every photo: max 0.0001, so person pixels are untouched everywhere. Max hole fraction before inpaint: 0.0-2.45 %.
- Review images (not in git): outputs/t09_review/<id>.jpg = [M3 mask overlay | bg_rgb] / [depth | last frame].

Results (AC2):
GOOD, ready for the 12/04 entry: golden, kensei-bike, kensei-veranda, taihei-restaurant, river-fishermen, taroko-gorge (DAv2), market-entrance (DAv2), taroko-field-trip.

BAD / WEAK, with reasons:
1. kensei-children: visible LaMa smears at disocclusions (a semi-transparent "ghost" leg/arm next to the boys on pan frames) because 8+ overlapping children cover 24 % of the image after dilation, so LaMa has little real background. All children (4.4-17.9 m) share one plane at d = 5.2 m, so the far kids by the shop move with near-plane parallax.
2. peng-family: 6 children cover 35 % (45 % after dilation); LaMa fills it with blotchy sofa/curtain texture that shows between the heads when the camera moves. The chair in front of the children is in the background layer (not in person_alpha), so its gaps show LaMa fill instead of legs at some frames. Indoor and close (4.2-7 m), so parallax is small; the video is acceptable but not a showcase.
3. nano-school: M3 (yolo_conf 0.4) masks only the teachers and a few children; most children stay in the background mesh. Small LaMa smears near the masked children are visible on pan frames. The white album border is estimated as very near by Depth Pro and stretches slightly at the frame edge.
4. taroko-field-trip (minor): M3 masks only about 10 of about 50 students; the rest are in the background mesh. It looks fine because they all stand at one depth, but those faces are rendered by the mesh, not the plane homography.

Notes for the write-up: un-detected people are never sent to a generative model as a whole, but pixels of an un-detected person that fall inside the dilated mask of a detected neighbour are filled by LaMa (nano-school, taroko-field-trip, kensei-children). They are mostly hidden by the person layer and only show at disocclusions.

Suggestions (not done here, need team decision): per-photo m3.yolo_conf lower (e.g. 0.25) for nano-school / taroko-field-trip; use pan_lr or a smaller max_translation_ratio for kensei-children and peng-family to reduce disocclusion; crop the album border of nano-school / taroko-field-trip in a per-photo step (would need an M1 option = interface change).
- uv run pytest -q: 105 passed.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:06:59Z

---

Assigned 2026-12-01 (Lefia): A = MarginalpersonQQ. Includes the per-photo samples/<id>/config.yaml for taroko-gorge and market-entrance (m2: depth_anything_v2) found in T-04.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Batch 25d run on all 11 samples (lab server, 192 s): outputs/videos/<id>_25d.mp4 for every photo, person-core diff <= 0.0001 everywhere. Added samples/taroko-gorge/config.yaml and samples/market-entrance/config.yaml (m2.model: depth_anything_v2). 8 photos are good for the 12/04 entry; kensei-children, peng-family and nano-school are weak (LaMa smears at disocclusions, large inpaint area, M3 missing many children), and taroko-field-trip is minor (M3 misses most students but looks fine). Reasons and suggestions are in the notes. uv run pytest -q: 105 passed.
<!-- SECTION:FINAL_SUMMARY:END -->
