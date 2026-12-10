---
id: T-13
title: 'Exp 1: three-version comparison'
status: To Do
assignee:
  - '@Lefia'
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-12-10T09:32:52Z'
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
- [ ] #1 Results table for every available version
- [ ] #2 Script in eval/ reproduces it
<!-- AC:END -->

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
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia): after the USR deadline. Course report date still TBD.

---
<!-- COMMENTS:END -->
