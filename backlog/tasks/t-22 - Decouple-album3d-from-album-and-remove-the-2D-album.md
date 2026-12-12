---
id: T-22
title: Decouple album3d from album and remove the 2D album
status: Done
assignee:
  - '@Lefia'
created_date: '2026-12-12T12:29:36Z'
updated_date: '2026-12-12T12:44:10Z'
labels:
  - interface-change
  - album3d
dependencies: []
priority: medium
ordinal: 22000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The 2D reminiscence album (`src/album.py`, T-15) is superseded by the interactive 3D album (`src/album3d.py`, T-19/T-20), which is the album shown at USR and deployed to GitHub Pages. album3d still imports `DEFAULT_QUESTIONS`/`HOLDINGS` from `src/album.py` and ships `src/album_assets/style.css` as its base stylesheet, so the 2D album cannot be deleted without first moving those pieces. Lefia decided (2026-12-12) to do both in one PR, in two commits: decouple first, then remove. Touches docs/interfaces.md (album.json reader, album output path): interface change approved by Lefia in chat on 2026-12-12.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 `src/album3d.py`, `src/album3d_assets/` and `tests/test_album3d.py` no longer import or copy anything from `src/album.py` or `src/album_assets/`
- [x] #2 The built outputs/album-3d page looks the same as before on desktop two-page view, phone width and print preview (before/after screenshots compared)
- [x] #3 `src/album.py`, `src/album_assets/` and `tests/test_album.py` are deleted
- [x] #4 README, docs/spec.md, docs/interfaces.md and docs/decisions.md describe album3d as the only album; the 2026-12-10 decision row is marked superseded, not deleted
- [x] #5 `uv run pytest -q` passes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Phase 1 (commit 1): move DEFAULT_QUESTIONS/HOLDINGS into src/album3d.py; inline the parts of album_assets/style.css album3d uses into album3d.css; drop the style.css copy + <link>; update tests; compare before/after screenshots.
Phase 2 (commit 2): delete src/album.py, src/album_assets/, tests/test_album.py; update README, spec 5.7, interfaces, decisions.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Phase 1 done (commit 1): album3d self-contained. Verified with a Playwright (Edge) script comparing getComputedStyle of every element + ::before/::after, before vs after, at 1440x900 and 390x844, screen and print, front page and #/photo/golden. Pixel diffs are useless here (wood/noise textures and grid mounts are random per load); after filtering properties that differ between two runs of the same build, the only differences were inside the front-page grid, whose tape/corner mounts are randomised (album3d.js ~263-286). Note: an existing outputs/album-3d/ keeps a stale style.css (build leaves other files alone); it is no longer linked.

Phase 2 done (commit 2): deleted src/album.py, src/album_assets/, tests/test_album.py; README mermaid/quick start, spec 5.7 (rewritten around album3d, same content rules), interfaces (album.json reader, output path) and decisions (new 2026-12-12 row; 2026-12-10 album3d row struck through, not deleted) updated. uv run pytest -q: 201 passed. Local gitignored outputs/album/ left in place for the owner to delete.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
album3d is self-contained and the 2D album is gone. Commit 1 moves DEFAULT_QUESTIONS/HOLDINGS into src/album3d.py and inlines the used part of album_assets/style.css at the top of album3d.css (cascade order kept); computed styles of every element were compared before/after on desktop/phone x screen/print and only the per-load random grid mounts differ. Commit 2 deletes src/album.py, src/album_assets/, tests/test_album.py and updates README, spec 5.7, interfaces and decisions. Lost on purpose: MP4 playback inside an album and --preview for unprocessed photos. Follow-up for the owner: old outputs/album-3d/ folders still hold an unused style.css until rebuilt into a clean folder; local outputs/album/ can be deleted by hand.
<!-- SECTION:FINAL_SUMMARY:END -->
