---
id: T-16
title: SVD license check vs competition IP clause
status: To Do
assignee:
  - '@Lefia'
created_date: '2026-11-27T06:30:40Z'
updated_date: '2026-11-30T08:45:03Z'
labels:
  - admin
milestone: m-1
dependencies: []
priority: high
ordinal: 16000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Check the Stability AI Community License for Stable Video Diffusion against the USR rule that transfers IP of entries to the organizer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 One paragraph in the notes: allowed or not, with links
<!-- AC:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T08:45:03Z

---

2026-11-30: also check ultralytics (YOLOv8 / SAM 2 wrapper) is AGPL-3.0 and our code goes to the organiser under the IP-transfer clause. Likely fine if the submitted code is published under AGPL-compatible terms, but confirm before 12/04 or switch M3 to a non-AGPL path (e.g. SAM 2 from facebookresearch, Apache-2.0, with a torchvision Mask R-CNN detector, BSD).

---
<!-- COMMENTS:END -->
