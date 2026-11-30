---
id: T-09
title: 'Batch run: all photos in 25d'
status: To Do
assignee: []
created_date: '2026-11-27T06:30:39Z'
updated_date: '2026-11-30T09:23:19Z'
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
