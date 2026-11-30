---
id: T-07
title: M6 Camera + compositing (25d)
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-30T07:24:59Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-06
references:
  - docs/spec.md
priority: high
ordinal: 7000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Core CV part: K_out, camera paths, background mesh with z-buffer, person plane homography H_i, composite, encode. See docs/spec.md M6.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 photos/golden/out_25d.mp4 is produced by one command
- [ ] #2 Acceptance criteria 1 and 3 in docs/spec.md section 7 pass
- [ ] #3 K[R|t], back-projection and homography are plain NumPy/OpenCV
<!-- AC:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T07:24:59Z

---

2026-11-30: 12/04 entry uses dolly_in and pan_lr only; orbit_small optional after submission.

---
<!-- COMMENTS:END -->
