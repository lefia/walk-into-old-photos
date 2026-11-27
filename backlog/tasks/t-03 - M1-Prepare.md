---
id: T-03
title: M1 Prepare
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-01
  - T-02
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
