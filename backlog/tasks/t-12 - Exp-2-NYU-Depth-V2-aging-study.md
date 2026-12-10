---
id: T-12
title: 'Exp 2: NYU Depth V2 aging study'
status: Done
assignee:
  - '@Lefia'
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-12-10T14:45:16Z'
due_date: '2026-12-13'
labels:
  - experiment
milestone: m-2
dependencies: []
references:
  - docs/spec.md
priority: medium
ordinal: 12000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Clean vs aged images, Depth Pro and Depth Anything V2, AbsRel and delta<1.25, one aging type at a time. See docs/spec.md section 6.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Results table for clean vs aged and per aging type, both models
- [x] #2 Script in eval/ reproduces the table with a fixed seed
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Smoke --limit 5. 2. Full run 654x9x2. 3. Record tables.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-10 (@Lefia): Reassigned to @Lefia ahead of the 2026-12-16 CV course final presentation.

2026-12-10 (from Opus 5.5 review): Record final Exp 2 results tables directly in these task notes once the lab GPU run completes (outputs/eval/ is gitignored, so T-14 depends on these notes).

2026-12-10 (code ready, NYU not downloaded, official run pending): eval/aging.py + eval/exp2_aging.py. Local smoke run passed with Depth Anything V2 on a synthetic NYU-format file, including resume after a truncated CSV; Depth Pro was not run locally (no checkpoint). Design choices: single conditions use strong settings; aged_all uses milder ones (COMBINED in eval/aging.py), because stacking all steps at full strength left an unreadable picture (AbsRel x12). Compare models with the affine columns only. per_image.csv refuses to resume if seed, ground truth or aging strength changed.

Lab GPU commands (repo root, checkpoints/depth_pro.pt must be present):
```bash
uv sync --group eval
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=<id>
# smoke test (downloads 2.8 GB to data/nyu/ the first time)
uv run --group eval python -m eval.exp2_aging --download --limit 5 --output outputs/eval/exp2-smoke
# full run: 654 images x 9 conditions x 2 models = 11772 predictions; safe to interrupt and repeat
uv run --group eval python -m eval.exp2_aging
# short on time: seeded random subset
uv run --group eval python -m eval.exp2_aging --limit 100
cat outputs/eval/exp2/summary.md    # paste into these notes for T-14
```

2026-12-10 official run (code b65aef7, RTX 5070 Ti 16 GB, 654 images x 9 conditions x 2 models = 11772 predictions, 2077 s):

NYU Depth V2 test split, 654 images, seed 0, ground truth `depths`, Eigen crop, 0.001 < gt < 10 m.

Model: depthpro

| condition | n | AbsRel aff ↓ | vs clean | δ<1.25 aff ↑ | AbsRel med ↓ | δ<1.25 med ↑ | AbsRel raw ↓ | δ<1.25 raw ↑ | f (px) | f drift |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| clean | 654 | 0.0550 | +0.0% | 0.9604 | 0.0621 | 0.9530 | 0.1005 | 0.9152 | 519.4 | 0.0% |
| grayscale | 654 | 0.0571 | +3.8% | 0.9582 | 0.0644 | 0.9493 | 0.1074 | 0.9001 | 518.7 | 0.4% |
| sepia | 654 | 0.0622 | +13.1% | 0.9524 | 0.0703 | 0.9415 | 0.1196 | 0.8760 | 518.6 | 1.1% |
| contrast_fade | 654 | 0.0553 | +0.5% | 0.9597 | 0.0623 | 0.9528 | 0.1030 | 0.9120 | 518.3 | 0.2% |
| grain | 654 | 0.0669 | +21.5% | 0.9491 | 0.0766 | 0.9324 | 0.1495 | 0.8102 | 523.4 | 1.0% |
| blur | 654 | 0.0570 | +3.6% | 0.9592 | 0.0650 | 0.9508 | 0.1157 | 0.8966 | 524.0 | 0.9% |
| scratch | 654 | 0.1485 | +169.7% | 0.7886 | 0.1081 | 0.8814 | 0.1365 | 0.8343 | 520.7 | 0.6% |
| jpeg | 654 | 0.0619 | +12.4% | 0.9541 | 0.0708 | 0.9412 | 0.1332 | 0.8548 | 580.2 | 11.7% |
| aged_all | 654 | 0.2919 | +430.3% | 0.4673 | 0.3263 | 0.5161 | 0.6696 | 0.0279 | 682.9 | 31.5% |

Model: depth_anything_v2

| condition | n | AbsRel aff ↓ | vs clean | δ<1.25 aff ↑ | AbsRel med ↓ | δ<1.25 med ↑ |
| --- | --- | --- | --- | --- | --- | --- |
| clean | 654 | 0.0619 | +0.0% | 0.9553 | 0.3478 | 0.4809 |
| grayscale | 654 | 0.0638 | +3.0% | 0.9531 | 0.3553 | 0.4780 |
| sepia | 654 | 0.0655 | +5.8% | 0.9510 | 0.3563 | 0.4753 |
| contrast_fade | 654 | 0.0628 | +1.4% | 0.9544 | 0.3492 | 0.4782 |
| grain | 654 | 0.0782 | +26.2% | 0.9352 | 0.3694 | 0.4643 |
| blur | 654 | 0.0648 | +4.6% | 0.9524 | 0.3534 | 0.4799 |
| scratch | 654 | 0.0855 | +38.1% | 0.9225 | 0.4110 | 0.4318 |
| jpeg | 654 | 0.0666 | +7.5% | 0.9507 | 0.3563 | 0.4757 |
| aged_all | 654 | 0.1113 | +79.6% | 0.8667 | 0.3841 | 0.4494 |

Reading the tables: on clean images Depth Pro is better (AbsRel aff 0.0550 vs 0.0619), but Depth Anything V2 is more robust: on aged_all 0.1113 vs 0.2919, on scratch 0.0855 vs 0.1485. Depth Pro is still ahead on every other single condition. Caveats: (1) scratch for Depth Pro is worse with aff (0.1485) than med (0.1081): probably thin scratches predicted as very near objects pull the disparity fit, so part of its scratch gap comes from the alignment (not verified). (2) aging is synthetic, on modern indoor NYU photos, at strengths we chose; aged_all uses milder steps than the single conditions, so its number is not comparable step by step. (3) JPEG and aged_all also break Depth Pro's focal length (drift 11.7 % and 31.5 %).
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia): depth-model experiment, after the USR deadline. Course report date still TBD.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Exp 2 run on all 654 NYU test images, both models, seed 0. Depth Pro is more accurate on clean images (AbsRel 0.0550 vs 0.0619); Depth Anything V2 is more robust when scratches or all aging effects are present (aged_all 0.1113 vs 0.2919). Tables and caveats in the notes.
<!-- SECTION:FINAL_SUMMARY:END -->
