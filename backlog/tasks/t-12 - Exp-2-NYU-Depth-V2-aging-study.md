---
id: T-12
title: 'Exp 2: NYU Depth V2 aging study'
status: To Do
assignee:
  - '@Lefia'
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-12-10T09:32:52Z'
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
- [ ] #1 Results table for clean vs aged and per aging type, both models
- [ ] #2 Script in eval/ reproduces the table with a fixed seed
<!-- AC:END -->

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
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia): depth-model experiment, after the USR deadline. Course report date still TBD.

---
<!-- COMMENTS:END -->
