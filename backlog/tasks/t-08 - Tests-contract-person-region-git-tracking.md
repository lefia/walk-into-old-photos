---
id: T-08
title: 'Tests: contract, person-region, git tracking'
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-27T06:48:29Z'
labels:
  - tests
milestone: m-0
dependencies:
  - T-01
references:
  - tests/README.md
priority: medium
ordinal: 8000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement every check listed in tests/README.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Each file in docs/interfaces.md: exists, dtype, shape (H, W) = restored.png, value range, units
- [ ] #2 restored.png H and W multiples of 8, long side <= 1536
- [ ] #3 bg_depth >= depth where person_alpha >= 128; equal outside the dilated mask
- [ ] #4 motion_mask has no overlap with dilate_person_mask; bg_frames bitwise equal to bg_rgb where motion_mask == 0
- [ ] #5 Person-region test per docs/spec.md section 7 criterion 3 (skipped if no person)
- [ ] #6 poses.npy shape (N, 4, 4) and frame 0 identity
- [ ] #7 run.py refuses a missing or invalid source.json
- [ ] #8 git tracks nothing under photos/, outputs/, weights/, and no *.mp4/*.pt/*.pth/*.ckpt/*.safetensors/*.onnx
- [ ] #9 uv run pytest is green on golden once t-07 is done
<!-- AC:END -->
