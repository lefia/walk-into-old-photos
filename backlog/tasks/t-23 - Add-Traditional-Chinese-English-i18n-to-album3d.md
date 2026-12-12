---
id: T-23
title: Add Traditional Chinese / English i18n to album3d
status: Done
assignee:
  - '@Lefia'
created_date: '2026-12-12T13:18:24Z'
updated_date: '2026-12-12T13:44:26Z'
labels:
  - interface-change
  - album3d
dependencies: []
documentation:
  - docs/interfaces.md
  - docs/spec.md
  - docs/decisions.md
priority: medium
ordinal: 23000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The interactive 3D reminiscence album (`album3d`) is currently Traditional Chinese only, while the CV course reviewers and two teammates read English. Adding a live zh-Hant / English toggle (defaulting to Traditional Chinese for elders) makes the same offline `file://` album usable for both audiences without rebuilding 3D scenes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/interfaces.md, docs/spec.md §5.7, and docs/decisions.md document optional per-photo `samples/<id>/album.en.json`, English place-name rules, field-level fallback, and static `i18n.js` UI strings
- [x] #2 All 11 samples have `samples/<id>/album.en.json` following reminiscence therapy rules (facts only, 3-level open questions, matching question counts, distinct English places across the 8 USR showcase photos)
- [x] #3 `src/album3d.py` resolves `DEFAULT_QUESTIONS_EN`, `HOLDINGS_EN`, and optional `album.en.json` into `data.js` (`en` object) and copies `src/album3d_assets/i18n.js`; `--cards` updates everything without rebuilding `scenes/*.js`
- [x] #4 Single global `中文 / EN` toggle sits outside `#cover` and `.book` (never opens cover on click or keyboard); switching updates UI, grid, active photo, and A4 print cache in place without page flip, grid mount reshuffle, hash change, or exiting 3D / AI transparency view
- [x] #5 Bundle stays strictly `file://`-compatible (no fetch/XHR/external URLs/history.replaceState) and uses `html[lang="en"]` CSS overrides (decimal lists, readable typography, no A4 print clipping)
- [x] #6 `uv run pytest -q` passes including `i18n.js` key/placeholder parity and `album.en.json` validation/fallback tests
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Update `docs/interfaces.md`, `docs/spec.md` §5.7, and `docs/decisions.md` for optional per-photo `samples/<id>/album.en.json`, English place-name romanization convention, field-level fallback, and Python-resolved content vs static UI `i18n.js`.
2. Add `samples/<id>/album.en.json` for all 11 samples (with verified, distinct English places and 3-level open reminiscence questions matching Chinese question counts).
3. Update `src/album3d.py` with `DEFAULT_QUESTIONS_EN`, `HOLDINGS_EN`, strict `place`/`caption`/`questions` validation for both `album.json` and `album.en.json`, `data.js` `en` block, and copying `src/album3d_assets/i18n.js`.
4. Add `src/album3d_assets/i18n.js` (`window.ALBUM_I18N = { "zh-Hant": {...}, "en": {...} };`), update `index.html`, `album3d.js`, and `album3d.css` with a single global language toggle (`中文 / EN`) outside `#cover` and `.book`, in-place language switching (`renderPhotoText`, in-place grid label updates, `finishFlip?.()`, print cache keyed by `${current}:${lang}`, no `history.replaceState` on `file://`, `html[lang="en"]` CSS + print rules, `window.__album.lang` / `setLang`).
5. Update `tests/test_album3d.py` (bundle file list, i18n.js parity & placeholder test, `album.en.json` validation & fallback, 8 showcase distinct English places & question counts, `file://` check, `__album` hooks) and run `uv run pytest -q` + `uv run python -m src.album3d --cards`.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented on branch feat/t23-album3d-i18n (delegated to Claude Opus 5.5, reviewed and LF-normalized + cover-reposition polish in setLang): added samples/*/album.en.json (11 samples), src/album3d_assets/i18n.js, DEFAULT_QUESTIONS_EN/HOLDINGS_EN/read_album() in src/album3d.py, single global #lang-toggle outside #cover and .book, in-place renderPhotoText()/updateGridText()/setLang(), html[lang='en'] CSS + A4 print rules, docs (interfaces.md, spec.md, decisions.md), and expanded tests/test_album3d.py. Verified with uv run python -m src.album3d --cards (scenes/*.js untouched) and uv run pytest -q. Pending visual check in browser for English 4-col contents grid, English A4 print preview, and mid-flip switch before marking Done.

Adjusted English AI legend wording and html[lang='en'] .note-slot font-size (1rem) after user visual review to prevent 4-line clipping inside the 4.6rem dock; user confirmed UI looks good. Rebuilt outputs/album-3d/ (--cards) and packaged outputs/album-3d.zip (27 files, POSIX paths, stale style.css removed). Full suite: 205 passed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added Traditional Chinese (default) / English i18n to album3d on branch feat/t23-album3d-i18n. Added per-photo samples/*/album.en.json for all 11 samples, static src/album3d_assets/i18n.js (window.ALBUM_I18N, file://-safe), Python resolution/validation (DEFAULT_QUESTIONS_EN, HOLDINGS_EN, read_album()) in src/album3d.py, single global #lang-toggle outside #cover and .book with in-place switching (no flip/reshuffle/3D-or-AI reset/hash change), html[lang='en'] CSS and A4 print adjustments, contract/spec/decision docs, and comprehensive tests in tests/test_album3d.py. Verified with uv run python -m src.album3d --cards and uv run pytest -q (205 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
