---
id: T-10
title: M5 procedural motion + dynamic mode
status: To Do
assignee:
  - '@Chiwa42'
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-12-01T09:07:00Z'
labels:
  - module
milestone: m-1
dependencies:
  - T-07
  - T-02
references:
  - docs/spec.md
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
- [ ] #2 Pixels outside motion_mask are bitwise static
<!-- AC:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia): B = Chiwa42. Needs the motion_mask.png files from T-02 AC #3. Also set m6.label_font to a Traditional Chinese font (e.g. Noto Sans TC, OFL, not committed if large) so the dynamic-mode AI label is in Chinese; today it falls back to English.

---
<!-- COMMENTS:END -->
