---
id: T-06
title: M4 Inpaint
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-30T09:23:20Z'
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

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T08:45:02Z

---

How to start: uv add simple-lama-inpainting; SimpleLama()(PIL image, PIL mask) returns a PIL image (mask 255 = fill). Heads-up: simple-lama-inpainting has pinned old Pillow (<10) in past releases while pyproject has pillow>=10. If uv add fails to resolve, load LaMa's TorchScript big-lama model directly with torch.jit.load (that is all SimpleLama does) instead of loosening our pins. LaMa output size may be padded to a multiple of 8; restored.png already is, so crop back to (H, W) anyway. Depth: cv2.inpaint on depth normalised to uint16 or float via the Telea method, then np.maximum(bg_depth, depth) where person_alpha >= 128.

---

created: 2026-11-30T08:58:52Z

---

Needs samples/golden/ from T-02 before you can run or test this module.

---

created: 2026-11-30T09:23:20Z

---

2026-11-30: samples/golden/ is on main once PR #3 merges; the 'needs golden' note above no longer applies.

---
<!-- COMMENTS:END -->
