---
id: T-09
title: 'Batch run: all photos in 25d'
status: To Do
assignee:
  - '@MarginalpersonQQ'
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-12-01T09:06:59Z'
labels:
  - run
milestone: m-1
dependencies:
  - T-07
  - T-02
priority: high
ordinal: 9000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Run the 25d pipeline on every sample, collect videos, list photos that look bad and why.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 outputs/videos/<id>_25d.mp4 exists for at least 6 (target 10-15) photos
- [ ] #2 Bad results are listed in the task notes with the reason
<!-- AC:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:06:59Z

---

Assigned 2026-12-01 (Lefia): A = MarginalpersonQQ. Includes the per-photo samples/<id>/config.yaml for taroko-gorge and market-entrance (m2: depth_anything_v2) found in T-04.

---
<!-- COMMENTS:END -->
