---
id: T-20
title: >-
  USR 12/19 final polish: AI transparency view toggle and album3d print/card
  fixes
status: To Do
assignee:
  - '@Lefia'
created_date: '2026-12-10T09:05:31Z'
due_date: '2026-12-18'
labels:
  - album
  - demo
milestone: m-1
dependencies:
  - T-19
references:
  - docs/spec.md
  - docs/reviews/2026-12-03-agy-album-3d-design.md
priority: medium
ordinal: 20000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Before the 2026-12-19 USR final live demo, add the spec section 5.7 P1 AI transparency view toggle (overlaying original person_alpha vs. M4 dilated LaMa-inpainted region on the still) and address remaining visual/UX gaps from docs/reviews/2026-12-03-agy-album-3d-design.md (distinct scene labels for the three Kensei-cho front-page cards and working @media print layout for album3d).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Photo page includes an AI transparency view toggle overlaying original person pixels and M4 dilated LaMa-inpainted area on the still
- [ ] #2 Front-page cards have distinct Traditional Chinese labels (no duplicate labels across the three Kensei-cho photos)
- [ ] #3 @media print produces clean one-photo-per-A4 pages with still image, archive facts, questions, ruled lines, and 陪伴 3 不
- [ ] #4 Works offline from file:// with uv run pytest -q green
<!-- AC:END -->
