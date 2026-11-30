---
id: T-15
title: Reminiscence album page (no invented stories)
status: To Do
assignee: []
created_date: '2026-11-27T06:30:40Z'
updated_date: '2026-11-30T06:58:23Z'
due_date: '2026-12-03'
labels:
  - demo
milestone: m-1
dependencies:
  - T-09
  - T-18
priority: high
ordinal: 15000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Static, offline HTML album for carers and family to look at old photos together with an elder (reminiscence use case for the USR entry). Back in scope 2026-11-30, see docs/decisions.md and docs/spec.md 5.7. One card per photo: original, out_25d.mp4 (and out_dynamic.mp4 if present), facts and credits from source.json (+ optional album.json), 2-3 open prompt questions. No invented story text: never write in the elder's voice, never invent names or events. Generator: src/album.py, run with uv run python -m src.album.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 outputs/album/index.html shows every processed photo: original, video(s), title, year, place if given, credit line (author, license, url)
- [ ] #2 Each card shows the album.json questions, or the default question set when album.json is missing
- [ ] #3 No caption text is AI-generated or written in first person; captions come only from source.json / album.json
- [ ] #4 Dynamic videos keep the burned-in AI label and the card says the background is partly AI-generated
- [ ] #5 Works offline from the outputs/album/ folder; print view puts one photo (original still + caption + questions) per A4 page
- [ ] #6 album.json written (place, caption, questions) for every photo shown in the USR entry
<!-- AC:END -->
