---
id: T-05
title: M3 Segment (YOLOv8-seg + SAM 2)
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-30T09:39:02Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-03
references:
  - docs/spec.md
priority: high
ordinal: 5000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
YOLOv8-seg person masks, refined by SAM 2 via ultralytics, feathered alpha. See docs/spec.md M3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 person_alpha.png for golden meets docs/interfaces.md
- [ ] #2 Person fully covered, edges soft, falls back to the YOLO mask if SAM 2 fails
<!-- AC:END -->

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
