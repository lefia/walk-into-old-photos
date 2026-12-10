---
id: T-19
title: Promote interactive 3D WebGL album into src/album3d.py
status: Done
assignee:
  - '@Lefia'
created_date: '2026-12-10T09:05:30Z'
updated_date: '2026-12-10T09:35:25Z'
due_date: '2026-12-12'
labels:
  - album
  - demo
milestone: m-2
dependencies:
  - T-09
  - T-15
references:
  - docs/spec.md
  - docs/interfaces.md
  - outputs/album-3d/build.py
priority: high
ordinal: 19000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The interactive WebGL 2 reminiscence album prototype built for the USR demo currently lives only in gitignored outputs/album-3d/ (untracked by git and separate from src/). It implements the real-time GPU counterpart of M6 (hand-written GLSL OpenCV K[R|t] projection of the M2-M4 depth mesh + planar person quad from restored.png/person_alpha.png) and will be demoed at both the 2026-12-16 CV presentation and the 2026-12-19 USR final. Promote its generator and static assets into src/album3d.py and src/album3d_assets/ alongside src/album.py without modifying docs/interfaces.md or breaking existing tests.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 src/album3d.py and src/album3d_assets/ are committed in git and rebuild a clean file:// bundle in outputs/album-3d/ via uv run python -m src.album3d
- [x] #2 src/album3d.py validates source.json licenses (PD/CC0/CC BY only) and reads only existing docs/interfaces.md outputs
- [x] #3 Existing src/album.py and tests/test_album.py remain intact and green
- [x] #4 tests/test_album3d.py covers scene export, inverse-depth packing, person bbox preservation, and license rejection
- [x] #5 uv run pytest -q passes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Copy index.html, album3d.css, album3d.js from outputs/album-3d/ to src/album3d_assets/ (style.css reused from src/album_assets/).
2. src/album3d.py: generator with licence validation, flat-depth guard, person bbox on alpha > 0, subset-safe data.js, --all / --cards / --output.
3. tests/test_album3d.py.
4. Smoke build of golden into a temporary folder, README wording, full test run, finalize.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-10: src/album3d.py + src/album3d_assets/ (index.html, album3d.css, album3d.js copied unchanged from the outputs/album-3d/ prototype; style.css comes from src/album_assets/ at build time). Changes from the prototype build.py: source.json checked as in run.py before anything is written, original.png read through src/common/io.py, flat depth guarded, no-person rule = no alpha >= 128 while the crop keeps the feathered edge (alpha > 0), data.js lists only the photos of that build, --all / --cards / --output.
Verification: uv run pytest -v = 195 passed. Built golden and all 8 default photos into a temporary outputs/album-3d-smoke (removed): card data equal and scenes byte-identical to the prototype, except 1 pixel each in the two taroko depth maps (off by 1 of 65535, rounding). No new browser test: the page code is unchanged. outputs/album-3d/ itself was not rebuilt.
AC #1: the files are in the working tree; 'committed in git' becomes true with Lefia's commit (agents were told not to commit).
Before 12/16 and 12/19: local photos/ were all made with Depth Anything V2. Run run.py --all on the lab server (Depth Pro on 9 photos, DAv2 on taroko-gorge and market-entrance), then uv run python -m src.album3d there, and check the corners again, because RANGE_OVERRIDE was tuned on the DAv2 depth.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Promoted the interactive 3D album from the untracked prototype to src/album3d.py + src/album3d_assets/ with 21 tests (tests/test_album3d.py); README quick start updated; src/album.py and tests/test_album.py untouched. Output matches the prototype; full suite 195 passed. Follow-ups: Lefia commits; rebuild from lab Depth Pro photos/ before the showcase; T-20 for the remaining polish.
<!-- SECTION:FINAL_SUMMARY:END -->
