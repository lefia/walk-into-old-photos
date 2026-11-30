---
id: T-18
title: 'Interface: album.json + licence list PD/CC0/CC BY'
status: To Do
assignee:
  - '@Lefia'
created_date: '2026-11-30T06:58:15Z'
updated_date: '2026-11-30T07:24:59Z'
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
Approved scope change 2026-11-30 (Lefia). (1) New optional input samples/<id>/album.json (place, caption, questions), read only by src/album.py. (2) source.json licence list becomes Public domain / CC0 / CC BY; CC BY-SA dropped because share-alike conflicts with the competition's CC BY-NC-SA 4.0 licence on entries. Spec text is in docs/interfaces.md and docs/spec.md 5.7 on branch claude/project-thread-qezewy; merging PR #1 counts as approval.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Lefia approves the album.json schema
- [ ] #2 docs/interfaces.md, docs/spec.md and docs/decisions.md describe album.json consistently
- [ ] #3 run.py rejects CC BY-SA in source.json (T-01 implements)
<!-- AC:END -->
