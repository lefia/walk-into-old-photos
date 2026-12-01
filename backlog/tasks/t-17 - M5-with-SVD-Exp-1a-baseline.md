---
id: T-17
title: M5 with SVD + Exp 1(a) baseline
status: To Do
assignee:
  - '@Chiwa42'
created_date: '2026-11-27T06:30:40Z'
updated_date: '2026-12-01T09:07:00Z'
labels:
  - module
milestone: m-1
dependencies:
  - T-10
  - T-16
references:
  - docs/spec.md
priority: medium
ordinal: 17000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
SVD img2vid-xt background motion composited inside motion_mask; also produce full-generative baseline videos for Exp 1(a). Lab GPU server (>= 16 GB with enable_model_cpu_offload, >= 24 GB without); Colab A100 as fallback. See docs/spec.md M5 and section 6.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 SVD background motion for 2-3 photos
- [ ] #2 Full-generative baseline videos for Exp 1(a)
- [ ] #3 GPU type, VRAM and runtime are in the notes
<!-- AC:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia): last priority, only if time allows and T-16 clears the licence.

---
<!-- COMMENTS:END -->
