---
id: T-06
title: M4 Inpaint
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-04
  - T-05
references:
  - docs/spec.md
priority: high
ordinal: 6000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
simple-lama-inpainting for RGB, cv2.inpaint for depth, using dilate_person_mask. See docs/spec.md M4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 bg_rgb.png and bg_depth.npy for golden meet docs/interfaces.md
- [ ] #2 No visible person ghost in bg_rgb.png
<!-- AC:END -->
