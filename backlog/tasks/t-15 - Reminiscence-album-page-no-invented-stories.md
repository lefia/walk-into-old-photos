---
id: T-15
title: Reminiscence album page (no invented stories)
status: To Do
assignee:
  - '@Chiwa42'
created_date: '2026-11-27T06:30:40Z'
updated_date: '2026-12-01T09:48:52Z'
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
- [ ] #1 outputs/album/index.html shows every processed photo with an archive zone (title, year, place, institution, credit line) and a blank 'your story' zone
- [x] #2 Each card shows the album.json questions, or the default three-level set (senses, era, personal) from spec 5.7
- [x] #3 No caption text is AI-generated or written in first person; captions come only from source.json / album.json
- [x] #4 Still photo first; video plays only on tap; body text >= 20 px
- [x] #5 Carer tip sheet (陪伴 3 不) on the front page and on every print page
- [ ] #6 Dynamic videos keep the burned-in AI label and the card says the background is partly AI-generated
- [x] #7 Opens by double-clicking index.html with the network off: no fetch/XHR, data in data.js, no external scripts or fonts
- [x] #8 Print view: one photo per A4 page with ruled lines for the elder's words
- [x] #9 album.json written for every photo shown in the USR entry
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
After 12/04 (P1): AI transparency view overlaying person_alpha and the M4 dilated mask.

Generate a standalone file:// album from source and album metadata and processed photos. Provide still-first playback, prompts and an A4 print layout. Use the existing album schema and verified catalog records for known holders.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented the offline album generator and A4 print layout under src/album.py and src/album_assets. All 11 samples include album.json with a place and three open prompts. T-18 was preserved. The album uses verified item-level catalog records for market-entrance (NCPI, NCP2025-009-0003) and nano-school (NMTH, 2004.020.0109.0037). Other holdings display 館藏機構未確認.

68 pytest checks passed. Edge opened the file:// album with HTTP and HTTPS blocked. On a fixture covering all 11 samples and two H.264 clips, verified no autoplay, both playback buttons, return to still, the dynamic disclosure, no network requests and 11 A4 pages with writing lines, credits and guidance. The generator copies videos byte for byte.

Pending production integration: T-09 has not supplied the batch videos in this checkout. Rebuild the album from those photos and inspect real dynamic video labels when dynamic outputs are available. The golden still and the complete still preview already build via the CLI.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia). The album.json schema is already defined (T-18 Done, docs/interfaces.md); follow it. B also writes the album.json files (AC #9).

---
<!-- COMMENTS:END -->
