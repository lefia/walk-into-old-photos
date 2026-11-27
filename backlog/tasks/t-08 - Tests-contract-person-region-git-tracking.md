---
id: T-08
title: 'Tests: contract, person-region, git tracking'
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-27T06:32:24Z'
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
- [ ] #1 pytest is green on golden once t-07 is done
- [ ] #2 Each file in docs/interfaces.md: exists, dtype, shape (H, W) = restored.png, value range, units
- [ ] #3 restored.png H and W multiples of 8, long side <= 1536
- [ ] #4 bg_depth >= depth where person_alpha >= 128; equal outside the dilated mask
- [ ] #5 motion_mask has no overlap with dilate_person_mask; bg_frames bitwise equal to bg_rgb where motion_mask == 0
- [ ] #6 Person-region test per docs/spec.md section 7 criterion 3 (skipped if no person)
- [ ] #7 poses.npy shape (N, 4, 4) and frame 0 identity
- [ ] #8 run.py refuses a missing or invalid source.json
- [ ] #9 git tracks nothing under photos/, outputs/, weights/, and no *.mp4/*.pt/*.pth/*.ckpt/*.safetensors/*.onnx
<!-- AC:END -->
