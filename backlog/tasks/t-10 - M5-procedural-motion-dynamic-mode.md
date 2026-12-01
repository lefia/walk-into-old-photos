---
id: T-10
title: M5 procedural motion + dynamic mode
status: To Do
assignee:
  - '@Chiwa42'
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-12-01T13:21:02Z'
labels:
  - module
milestone: m-1
dependencies:
  - T-07
  - T-02
references:
  - docs/spec.md
modified_files:
  - src/m5_motion.py
  - tests/test_m5.py
priority: medium
ordinal: 10000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Procedural flow loop inside motion_mask with inward-only feathering; dynamic mode end to end with the AI label. See docs/spec.md M5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 out_dynamic.mp4 with the AI label for 2-3 photos
- [x] #2 Pixels outside motion_mask are bitwise static
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Implement the CPU procedural loop and output contract with synthetic masks and existing M4 outputs. Keep M6 video integration open until T-07 and the T-02 sample masks are available.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented CPU procedural flow in src/m5_motion.py. It resizes and binarizes the input mask, excludes the shared dilated person mask, cross-fades wrapped texture samples, feathers inward and writes exactly N numbered PNGs. Repeated runs remove stale numbered frames. Added the T-08 M5 tests in tests/test_m5.py.

uv run --no-sync pytest -q: 80 passed. Golden and river-fishermen each produced 25 frames with exact RGB equality outside the effective mask and no overlap with protected person pixels. M5 runtime on local Windows CPU: 2.875 s (golden), 2.975 s (river-fishermen). River depth for this check used the M2 Depth Anything V2 fallback. Both runs used scratch masks; they are not the T-02 submission masks.

AC #1 remains open until T-02 supplies the sample masks and T-07 provides M6. Run those samples individually in dynamic mode and confirm the burned-in Chinese label with a Traditional Chinese font configured via m6.label_font.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia): B = Chiwa42. Needs the motion_mask.png files from T-02 AC #3. Also set m6.label_font to a Traditional Chinese font (e.g. Noto Sans TC, OFL, not committed if large) so the dynamic-mode AI label is in Chinese; today it falls back to English.

---
<!-- COMMENTS:END -->
