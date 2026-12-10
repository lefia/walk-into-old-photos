---
id: T-08
title: 'Tests: contract, person-region, git tracking'
status: Done
assignee:
  - '@Lefia'
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-12-10T09:16:04Z'
due_date: '2026-12-11'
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
- [x] #1 Each file in docs/interfaces.md: exists, dtype, shape (H, W) = restored.png, value range, units
- [x] #2 restored.png H and W multiples of 8, long side <= 1536
- [x] #3 bg_depth >= depth where person_alpha >= 128; equal outside the dilated mask
- [x] #4 motion_mask has no overlap with dilate_person_mask; bg_frames bitwise equal to bg_rgb where motion_mask == 0
- [x] #5 Person-region test per docs/spec.md section 7 criterion 3 (skipped if no person)
- [x] #6 poses.npy shape (N, 4, 4) and frame 0 identity
- [x] #7 run.py refuses a missing or invalid source.json
- [x] #8 git tracks nothing under photos/, outputs/, weights/, and no *.mp4/*.pt/*.pth/*.ckpt/*.safetensors/*.onnx
- [x] #9 uv run pytest is green on golden once t-07 is done
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. tests/test_contract.py: golden M6 artifacts (poses.npy, camera.json, out_25d.mp4, meta.json) and the M5 contract on real river-fishermen outputs (skip if absent).
2. tests/test_git_tracking.py: AC #8 via git ls-files.
3. Run uv run pytest -v, map every AC to a passing test, finalize.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-10 (@Lefia): Verified uv run pytest -q passes 105 tests on golden (AC #1-#7 and #9 are already implemented and passing). Remaining: add git-tracking test for AC #8 (verifying photos/, outputs/, weights/, checkpoints/, and binary video/weight extensions are untracked) and verify/check all ACs.

2026-12-10 correction (after Opus 5.5 plan review): Previous note overstated AC #1-#7 coverage. Actual remaining gaps: (a) AC #1/#6 need golden artifact checks on real photos/golden/{poses.npy, camera.json, out_25d.mp4, meta.json}; (b) AC #4 cannot run on golden (no motion_mask/bg_frames) so verify on photos/river-fishermen/ when present (skip if absent) alongside synthetic M5 tests; (c) AC #8 needs tests/test_git_tracking.py.

2026-12-10: uv run pytest -v = 114 passed, 0 skipped (local Windows, CPU, photos/ present). Evidence per AC: #1 test_m1..m4 golden contract tests + tests/test_contract.py (poses.npy, camera.json, out_25d.mp4 codec/size/frame count, meta.json); #2 test_m1.py::test_golden_restored_contract; #3 test_m4.py::test_golden_background_contract; #4 test_contract.py::test_dynamic_background_contract on the real river-fishermen, taroko-field-trip and taroko-gorge outputs (golden has no motion mask) + synthetic test_m5.py; #5 test_m6.py::test_golden_person_region_unchanged (dolly_in, pan_lr); #6 test_contract.py::test_golden_poses; #7 test_run.py; #8 test_git_tracking.py; #9 full suite. Real-file tests skip when photos/ is absent, so a fresh clone must run the pipeline before they count.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T09:39:02Z

---

2026-11-30: T-08 can start now, but M2-M6 are still stubs and golden has no motion_mask.png. Tests for a module's outputs must skip (pytest.skip) until that module's files exist, so pytest stays green while modules are in progress.

---

author: @claude
created: 2026-12-01T09:07:00Z

---

Split 2026-12-01 (Lefia): each person adds the tests for their own modules (A: M1/M2/M6, B: M3/M4/M5). A also owns AC #8 (git tracking) and AC #9 (suite green on golden), done at the end of T-09.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added tests/test_contract.py (M6 golden files, meta.json, and the M5 contract on the three real dynamic samples) and tests/test_git_tracking.py (no tracked photos/outputs/weights/checkpoints/NYU data, videos or weight files). Full suite: 114 passed, 0 skipped. Caveat: real-file checks skip without local photos/.
<!-- SECTION:FINAL_SUMMARY:END -->
