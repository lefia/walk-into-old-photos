---
id: T-05
title: M3 Segment (YOLOv8-seg + SAM 2)
status: Done
assignee:
  - '@Chiwa42'
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-12-01T05:48:20Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-03
references:
  - docs/spec.md
modified_files:
  - src/m3_segment.py
  - tests/test_m3.py
  - pyproject.toml
  - uv.lock
priority: high
ordinal: 5000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
YOLOv8-seg person masks, refined by SAM 2 via ultralytics, feathered alpha. See docs/spec.md M3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 person_alpha.png for golden meets docs/interfaces.md
- [x] #2 Person fully covered, edges soft, falls back to the YOLO mask if SAM 2 fails
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Run YOLOv8-seg on restored.png, refine each person mask with SAM 2 when available, save the feathered union, then verify the contract and fallback on golden.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Golden ran YOLOv8x-seg + SAM 2 on local Windows CPU (CUDA unavailable in the locked Windows torch build), 95.344 s including first weight downloads. Visual overlay covers all three visible people. Tests verify golden alpha shape and feather, simulated SAM failure fallback, and all-zero output when no person is found. Ultralytics headless distribution preserves the existing OpenCV backend.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T08:45:02Z

---

How to start: uv add ultralytics. YOLO('yolov8x-seg.pt')(img_rgb) -> keep boxes with cls == 0 (person) and conf >= m3.yolo_conf; union of results[0].masks.data resized to (H, W). Refine: SAM('sam2_b.pt')(img, bboxes=[[x1,y1,x2,y2], ...]) and union its masks; on any exception keep the YOLO mask. Feather with cv2.GaussianBlur by m3.feather_px, then set the binary interior back to 255. Weights download automatically on first use (needs internet on the lab server). Licence note: ultralytics is AGPL-3.0; flagged in T-16.

---

created: 2026-11-30T08:58:52Z

---

Needs samples/golden/ from T-02 before you can run or test this module.

---

created: 2026-11-30T09:23:20Z

---

2026-11-30: samples/golden/ is on main once PR #3 merges; the 'needs golden' note above no longer applies.

---

created: 2026-11-30T09:39:02Z

---

2026-11-30: M3 needs the GPU too. Before starting, run uv sync on the lab server and check torch.cuda.is_available() (the T-04 AC), or agree with whoever does T-04 who checks it first.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented person segmentation and SAM 2 refinement with YOLO fallback. Golden output and M3 tests verified.
<!-- SECTION:FINAL_SUMMARY:END -->
