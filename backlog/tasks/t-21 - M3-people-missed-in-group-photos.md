---
id: T-21
title: 'M3: people missed in group photos'
status: Done
assignee:
  - '@Lefia'
created_date: '2026-12-10T14:53:59Z'
updated_date: '2026-12-10T15:06:51Z'
labels:
  - module
milestone: m-2
dependencies: []
priority: high
ordinal: 21000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
M3 runs YOLO at ultralytics' default 640 px on 1536 px photos, so small or partly hidden people are missed (found while checking Exp 1, 2026-12-10). Missed people stay in the background layer; where they touch another person's dilated mask, LaMa fills over them, which breaks AGENTS.md rule 1. Worst: nano-school and taroko-field-trip; also taihei-restaurant.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Share of detected faces covered by person_alpha is measured before and after on all 11 photos
- [x] #2 No visible person's face is altered by the background fill on the showcase photos, or the remaining cases are listed
- [x] #3 Exp 1 is re-run and the new table is in the notes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Run YOLO at the photo's own size. 2. Sweep size and confidence against face coverage; inspect masks for false positives. 3. Re-run pipeline and Exp 1. Do not change configs/default.yaml without approval.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Cause: YOLO ran at 640 px on 1536 px photos. Fix: src/m3_segment.py (sizes 640/1536/2048, SAM 2 in batches of 16) and samples/nano-school, samples/taroko-field-trip config.yaml (yolo_conf 0.1). configs/default.yaml unchanged.

Face coverage (insightface detections whose inner ellipse is at least 90 % person_alpha >= 128; eval-only detector, so people it does not find are not counted):

| photo | faces | covered before | covered after | touched by the background fill before | after |
| --- | --- | --- | --- | --- | --- |
| nano-school | 40 | 12 | 38 | 8 | 2 |
| taroko-field-trip | 45 | 9 | 45 | 6 | 0 |
| taihei-restaurant | 8 | 6 | 8 | 0 | 0 |
| other 8 photos | 29 | 29 | 29 | 0 | 0 |
| total | 122 | 56 | 120 | 14 | 2 |

Remaining: two nano-school detections (in the review overlay the uncovered ones are faces mostly hidden by a book or another child). nano-school is not a showcase photo. Checked by eye: masks of all 11 photos; a book and a desk in nano-school now count as person, which is harmless (they move with the people). Not re-checked: the album and other USR deliverables, which must be rebuilt from new photos/ output.

Exp 1 re-run with the new masks (replaces the T-13 table; the first table only scored faces inside the old masks):

Full set: (a) vs (b), n = 11

Photos: golden, kensei-bike, kensei-children, kensei-veranda, market-entrance, nano-school, peng-family, river-fishermen, taihei-restaurant, taroko-field-trip, taroko-gorge

| version | photos | photos with faces | ArcFace mean ↑ | ArcFace min ↑ | face det. rate ↑ | person MAE pre-encode ↓ | person MAE decoded ↓ | RAFT warp err ↓ | mean flow (px) | valid flow |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| (a) full generative (SVD) | 11 | 10 | 0.213 | -0.118 | 0.545 | N/A (no camera pose) | N/A (no camera pose) | 3.626 | 1.444 | 0.949 |
| (b) 2.5D | 11 | 11 | 0.948 | 0.288 | 0.976 | 0.000 | 1.272 | 1.149 | 0.166 | 0.992 |

Dynamic subset: (a) vs (b) vs (c), n = 3

Photos: river-fishermen, taroko-gorge, taroko-field-trip

| version | photos | photos with faces | ArcFace mean ↑ | ArcFace min ↑ | face det. rate ↑ | person MAE pre-encode ↓ | person MAE decoded ↓ | RAFT warp err ↓ | mean flow (px) | valid flow |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| (a) full generative (SVD) | 3 | 3 | 0.163 | -0.118 | 0.478 | N/A (no camera pose) | N/A (no camera pose) | 4.349 | 1.527 | 0.923 |
| (b) 2.5D | 3 | 3 | 0.922 | 0.629 | 0.996 | 0.000 | 1.514 | 1.075 | 0.175 | 0.992 |
| (c) dynamic | 3 | 3 | 0.921 | 0.631 | 0.996 | 0.000 | 1.512 | 1.105 | 0.176 | 0.992 |
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
M3 now covers 120 of 122 detected faces (was 56). Exp 1 re-run: conclusions unchanged (ArcFace mean SVD 0.213, 2.5D 0.948, dynamic subset 0.921). 198 tests pass. Two nano-school faces remain partly uncovered; USR album must be rebuilt.
<!-- SECTION:FINAL_SUMMARY:END -->
