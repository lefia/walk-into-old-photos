---
id: T-05
title: M3 Segment (YOLOv8-seg + SAM 2)
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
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
