---
id: T-03
title: M1 Prepare
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-30T09:39:02Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-01
references:
  - docs/spec.md
priority: high
ordinal: 3000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Resize to long side <= 1536, RGB uint8, crop so H and W are multiples of 8. See docs/spec.md M1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 photos/golden/restored.png meets docs/interfaces.md
- [ ] #2 Contract tests for restored.png pass
<!-- AC:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T07:38:12Z

---

2026-11-30 (T-01): src/m1_prepare.py already does resize to m1.max_long_side, RGB uint8, crop to multiples of 8, optional denoise, append_meta. Remaining for T-03: check on golden once T-02 adds it, decide denoise strength, ESRGAN stays P2.

---

created: 2026-11-30T09:39:02Z

---

2026-11-30: update to the note above: golden is already in (PR #3); M1 runs on it (restored.png 1536x1000). Remaining: check restored.png against docs/interfaces.md, decide denoise strength.

---
<!-- COMMENTS:END -->
