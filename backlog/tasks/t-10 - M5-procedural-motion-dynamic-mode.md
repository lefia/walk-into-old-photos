---
id: T-10
title: M5 procedural motion + dynamic mode
status: Done
assignee:
  - '@Chiwa42'
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-12-02T02:19:02Z'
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
- [x] #1 out_dynamic.mp4 with the AI label for 2-3 photos
- [x] #2 Pixels outside motion_mask are bitwise static
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Implement the CPU procedural loop and output contract with synthetic masks and existing M4 outputs. Keep M6 video integration open until T-07 and the T-02 sample masks are available.

Run the three approved T-02 masks through M1-M6 on the merged main revision and verify the encoded clips and Traditional Chinese AI label.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented CPU procedural flow in src/m5_motion.py. It resizes and binarizes the input mask, excludes the shared dilated person mask, cross-fades wrapped texture samples, feathers inward and writes exactly N numbered PNGs. Repeated runs remove stale numbered frames. Added the T-08 M5 tests in tests/test_m5.py.

uv run --no-sync pytest -q: 80 passed. Golden and river-fishermen each produced 25 frames with exact RGB equality outside the effective mask and no overlap with protected person pixels. M5 runtime on local Windows CPU: 2.875 s (golden), 2.975 s (river-fishermen). River depth for this check used the M2 Depth Anything V2 fallback. Both runs used scratch masks; they are not the T-02 submission masks.

AC #1 remains open until T-02 supplies the sample masks and T-07 provides M6. Run those samples individually in dynamic mode and confirm the burned-in Chinese label with a Traditional Chinese font configured via m6.label_font.

2026-12-02 final verification on merged main f404e41: ran M1-M6 with the official T-02 masks for river-fishermen, taroko-gorge, and taroko-field-trip. Used a local Intel Core i5-12400F CPU (no GPU compute), the Depth Anything V2 fallback, and Microsoft JhengHei configured through the existing per-photo m6.label_font option.

All three clips decoded as H.264 yuv420p, 25 frames at 8 fps. Verified the configured Traditional Chinese AI label in every decoded frame and visually inspected all three clips at their midpoint. All 25 pre-camera background frames matched bg_rgb pixel-for-pixel outside each effective mask, and the masks excluded the dilated person region.

M5/M6 seconds: river-fishermen 4.179/14.558, taroko-gorge 2.879/6.889, taroko-field-trip 2.599/6.718. uv run --no-sync pytest -q: 105 passed. The local MP4s are in photos/<id>/ and copied to outputs/videos/<id>_dynamic.mp4.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia): B = Chiwa42. Needs the motion_mask.png files from T-02 AC #3. Also set m6.label_font to a Traditional Chinese font (e.g. Noto Sans TC, OFL, not committed if large) so the dynamic-mode AI label is in Chinese; today it falls back to English.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
M5 procedural background motion and M6 integration verified end to end on three official samples. All output clips feature the burned-in Traditional Chinese AI label and the M5 pixel contract is satisfied.
<!-- SECTION:FINAL_SUMMARY:END -->
