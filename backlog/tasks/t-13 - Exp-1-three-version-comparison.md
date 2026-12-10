---
id: T-13
title: 'Exp 1: three-version comparison'
status: Done
assignee:
  - '@Lefia'
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-12-10T15:06:51Z'
due_date: '2026-12-14'
labels:
  - experiment
milestone: m-2
dependencies:
  - T-09
references:
  - docs/spec.md
priority: medium
ordinal: 13000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Full-generative baseline vs 25d vs dynamic: ArcFace mean/min, person-region change, RAFT warping error. See docs/spec.md section 6.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Results table for every available version
- [x] #2 Script in eval/ reproduces it
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Smoke on golden + river-fishermen. 2. exp1_eval --all after T-17. 3. Record tables.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Run version (a) only if T-17 is done; otherwise report it as not run.

2026-12-10 (@Lefia): Reassigned to @Lefia ahead of the 2026-12-16 CV course final presentation. Consumes Exp 1(a) SVD videos from T-17 when available.

2026-12-10 (from Opus 5.5 review): Run Exp 1 on lab server after re-running run.py --all with the official M2 models (Depth Pro on 9 samples, DAv2 on taroko-gorge & market-entrance — local Windows photos/ are DAv2-only). Record final Exp 1 results tables in these task notes for T-14.

2026-12-10 (code ready, official run pending): eval/exp1_eval.py. Local smoke run passed end to end on river-fishermen + kensei-bike (CPU, RAFT small, a copy of the 25d video standing in for SVD, DAv2 photos/ -> numbers not reportable): person MAE pre-encode 0.000, decoded about 1.2, ArcFace 0.96-0.98. Notes for the report: (1) (c) is measured on the same frames without the burned-in AI label; on river-fishermen the label overlaps the fisherman and alone raised the decoded person MAE from 1.20 to 2.74. (2) Person MAE is N/A for (a), no camera pose. (3) Read ArcFace with face_det_rate and RAFT error with mean_flow_px. (4) If SVD videos are missing, (a) is reported as not run.

Lab GPU commands (after the T-17 block, which also rebuilds photos/ with the official M2 models):
```bash
# smoke test
CUDA_VISIBLE_DEVICES=<id> uv run --group eval python -m eval.exp1_eval --photos golden river-fishermen --output outputs/eval/exp1-smoke
# full run: 8 showcase photos, or --all for 11
CUDA_VISIBLE_DEVICES=<id> uv run --group eval python -m eval.exp1_eval --all
cat outputs/eval/exp1/summary.md    # paste into these notes for T-14
```
ArcFace runs on CPU (about 1 s per frame locally).

2026-12-10 official run (code b65aef7, 11 photos, all M2 models match the official config):

## Full set: (a) vs (b), n = 11

Photos: golden, kensei-bike, kensei-children, kensei-veranda, market-entrance, nano-school, peng-family, river-fishermen, taihei-restaurant, taroko-field-trip, taroko-gorge

| version | photos | photos with faces | ArcFace mean ↑ | ArcFace min ↑ | face det. rate ↑ | person MAE pre-encode ↓ | person MAE decoded ↓ | RAFT warp err ↓ | mean flow (px) | valid flow |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| (a) full generative (SVD) | 11 | 10 | 0.211 | -0.087 | 0.597 | N/A (no camera pose) | N/A (no camera pose) | 3.626 | 1.444 | 0.949 |
| (b) 2.5D | 11 | 11 | 0.950 | 0.347 | 0.965 | 0.000 | 1.258 | 1.153 | 0.169 | 0.992 |

## Dynamic subset: (a) vs (b) vs (c), n = 3

Photos: river-fishermen, taroko-gorge, taroko-field-trip

| version | photos | photos with faces | ArcFace mean ↑ | ArcFace min ↑ | face det. rate ↑ | person MAE pre-encode ↓ | person MAE decoded ↓ | RAFT warp err ↓ | mean flow (px) | valid flow |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| (a) full generative (SVD) | 3 | 3 | 0.155 | -0.056 | 0.502 | N/A (no camera pose) | N/A (no camera pose) | 4.349 | 1.527 | 0.923 |
| (b) 2.5D | 3 | 3 | 0.916 | 0.686 | 0.996 | 0.000 | 1.488 | 1.053 | 0.174 | 0.992 |
| (c) dynamic | 3 | 3 | 0.916 | 0.655 | 0.987 | 0.000 | 1.487 | 1.083 | 0.175 | 0.992 |

Checks done on these numbers (outputs/eval/exp1-diag/, gitignored):
- Resolution control: the photo resized to SVD size and back, without SVD, keeps ArcFace 0.898 (detection 0.993). SVD frame 0 is already 0.257, so the low score of (a) is not just lost resolution. Single-frame diagnostic, not a reported metric.
- ArcFace of (a) is over tracked detections only; a tracker can end on another person, so always quote it with the 0.597 detection rate. kensei-bike has no tracked face at all in (a) and is missing from the ArcFace mean (10 photos, not 11).
- (b) LIMITATION, must be said in the report: person MAE 0.000 covers only the core of the M3 mask, so it cannot see people M3 missed. nano-school face 12 (the child partly hidden behind another): the head is outside the mask and the background fill erased it. taihei-restaurant face 5: the cap is partly refilled. nano-school face 11: the child behind is kept but ArcFace drops to 0.50, detection 0.40. So 'faces stay exact' holds for segmented people only.
- Low ArcFace for kensei-children face 6 and the three taroko-gorge faces: small, dark or profile faces that look unchanged by eye.
- mean flow differs about 8x between (a) and (b) (1.44 vs 0.17 px), so a lower RAFT error for (b) partly means less motion; do not present it as pure quality.

2026-12-10 CORRECTION: the Exp 1 table above is superseded, use the one in T-21. It scored only faces inside the old M3 masks (12 of 40 in nano-school, 9 of 45 in taroko-field-trip). New ArcFace mean: (a) 0.213 at detection 0.545, (b) 0.948 at 0.976. The nano-school and taihei-restaurant mask problems listed above are fixed in T-21.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia): after the USR deadline. Course report date still TBD.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Exp 1 run on all 11 photos; final numbers are in T-21 after the M3 fix. ArcFace mean: (a) SVD 0.213 vs (b) 2.5D 0.948; dynamic subset (n=3) (a) 0.163, (b) 0.922, (c) 0.921.
<!-- SECTION:FINAL_SUMMARY:END -->
