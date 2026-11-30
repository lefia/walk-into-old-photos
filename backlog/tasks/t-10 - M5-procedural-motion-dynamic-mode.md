---
id: T-10
title: M5 procedural motion + dynamic mode
status: To Do
assignee: []
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-11-30T09:39:02Z'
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
