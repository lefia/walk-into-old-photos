---
id: T-18
title: 'Interface: optional samples/<id>/album.json for the reminiscence album'
status: To Do
assignee:
  - '@Lefia'
created_date: '2026-11-30T06:58:15Z'
due_date: '2026-12-01'
labels:
  - interface-change
milestone: m-1
dependencies: []
references:
  - docs/interfaces.md
priority: high
ordinal: 18000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Approved scope change 2026-11-30 (Lefia): the reminiscence album (T-15) is back in the 12/04 entry. It needs a place for per-photo facts and carer prompt questions. Proposal: optional input samples/<id>/album.json with keys place (str), caption (str, factual, Traditional Chinese), questions (list of 2-3 str). Read only by src/album.py, not by M1-M6. Spec text is already drafted in docs/interfaces.md and docs/spec.md 5.7 on branch claude/project-thread-qezewy; merging that PR counts as approval.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Lefia approves the album.json schema
- [ ] #2 docs/interfaces.md, docs/spec.md and docs/decisions.md describe album.json consistently
<!-- AC:END -->
