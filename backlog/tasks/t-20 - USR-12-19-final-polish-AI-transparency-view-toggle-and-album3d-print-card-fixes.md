---
id: T-20
title: >-
  USR 12/19 final polish: AI transparency view toggle and album3d print/card
  fixes
status: Done
assignee:
  - '@Lefia'
created_date: '2026-12-10T09:05:31Z'
updated_date: '2026-12-11T11:16:34Z'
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
- [x] #1 Photo page includes an AI transparency view toggle overlaying original person pixels and M4 dilated LaMa-inpainted area on the still
- [x] #2 Front-page cards have distinct Traditional Chinese labels (no duplicate labels across the three Kensei-cho photos)
- [x] #3 @media print produces clean one-photo-per-A4 pages with still image, archive facts, questions, ruled lines, and 陪伴 3 不
- [x] #4 Works offline from file:// with uv run pytest -q green
- [x] #5 User-facing camera range slider and redundant 3D text block are removed; entering 3D or toggling AI transparency causes zero layout jump (AI disclosure carried by the AI transparency toggle and legend)
- [x] #6 Desktop two-page book fits comfortably within a single viewport without vertical overflow (body text >= 20px) and has a warm vintage desk background
- [x] #7 Turning between previous/next photo pages causes zero shift on the stationary photo
- [x] #8 Photo mounts use varied vintage album decorations (washi tape, archival corners, paperclip/subtle ornaments) via pure offline CSS/SVG without altering photo pixels
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Distinct front-page card labels (AC #2): update factual Traditional Chinese `place` strings in `samples/{golden,kensei-bike,kensei-veranda}/album.json` (臺北市建成町・菜攤, 臺北市建成町・騎樓腳踏車, 臺北市建成町・騎樓) without changing the `album.json` schema. Keep all 8 USR card labels distinct and factual.
2. AI transparency view toggle (AC #1): pass per-photo `dilate_px` (from `load_config(sample / "config.yaml")["m4"]["dilate_px"]`, default 15) in `src/album3d.py` `card()` so `--cards` updates `data.js` without touching formal `outputs/album-3d/scenes/`. In `album3d.js`, add an "AI 處理範圍" toggle button on each photo page that lazy-loads `scenes/<id>.js`, extracts `person` RGBA alpha (the formal T-21 `person_alpha`), computes the exact elliptical dilation of radius `dilate_px` client-side (matching `dilate_person_mask`), aligns the overlay to `scene.meta.width x scene.meta.height` top-left inside `still` (handling <=7px M1 multiple-of-8 crop difference), and renders two translucent layers (original person pixels vs. M4 dilated LaMa-inpainted background region) plus legend. Auto-close overlay on 3D entry, photo navigation, or Escape; gracefully handle no-person scenes.
3. Zero-shift 3D mode & remove range slider (AC #5): remove the user-facing `#range-control` UI from `index.html`, `album3d.css`, and `album3d.js` (keep per-photo `p.range` and `window.__album.setRange()`). Keep the action bar single-row and pre-reserve a fixed-height disclosure/legend slot so entering 3D (which must display the required AI disclosure line) or toggling AI transparency causes zero vertical layout jump.
4. Viewport-fitted compact book & fix page-turn photo shift (AC #6, #7): give the desktop two-page `.book` a consistent, viewport-fitted fixed height/proportion (fitting comfortably inside one desktop/laptop viewport while keeping all body text >= 20px and WCAG AA contrast) with flexible stage sizing (`min-height: 0`). Ensure page-flip snapshots and `.flip-under` share identical locked dimensions so the stationary page never shifts during prev/next page turns. Keep mobile/narrow viewports cleanly scrollable single-page.
5. Vintage album decorations & nostalgic tabletop background (AC #8): replace monotonous black triangular photo corners with varied tactile archival mounts per photo (translucent torn-edge washi tape in vintage palettes/angles, embossed/gold vintage photo corners, paperclip accent, subtle archival page-corner botanical/postmark line art—all pure CSS/inline SVG, offline `file://`, zero CSS filters on photo/canvas pixels). Upgrade the desk background to a warm vintage wood-grain tabletop with soft desk-lamp vignette. Add a quiet static front-page cue noting photos support interactive 3D view and a subtle warm-gold frame cue while in 3D mode.
6. A4 `@media print` worksheets (AC #3): build clean print layout decoupled from `style.css` legacy print selectors; support printing all 8 photos as 8 A4 pages from the contents spread and the current photo as 1 A4 page from a photo spread (plus an unobtrusive print button), forcing still photos (never WebGL canvas), archive facts + source URL, prompt questions, ruled write lines, and 陪伴 3 不 on every printed A4 page.
7. Verification (AC #4): add/update unit tests in `tests/test_album3d.py`, rebuild preview with `uv run python -m src.album3d --cards` (never overwriting `outputs/album-3d/scenes/`), and verify `uv run pytest -q` passes.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 (Claude Code, implementation pass; waiting for independent review):
- Cards: place labels of golden/kensei-bike/kensei-veranda now name the scene; the 8 USR cards are distinct (tested). On the contents page the part after ・ goes on its own line.
- AI view: card() writes dilate_px; dilateEllipse() in album3d.js matches src/common/masks.py pixel for pixel (pytest runs the JS in Node, skipped if Node is missing), about 8 ms at 1536x1000. Overlay is its own canvas over the still, mask at (0,0).
- Layout: two-page book has one fixed height (31-46rem) when the window is at least 1200x640 CSS px; smaller or shorter windows scroll, so 20 px text is never crushed. .note-slot and .walk-swap overlap their children in one grid cell (hidden ones keep their room), so still/3D/AI never shift. Do not turn these back into display:none.
- Flip: cloned pages lose their ids, so style page content by class, not id. Headless Edge: the resting page is pixel-identical before and during a turn (1366x768, 1024x768).
- Print: #print-sheets is the only thing printed; contents = 8 A4 pages, photo = 1 A4 page (checked as PDF). style.css print rules are overridden in album3d.css.
- Checked in headless Edge (file://) at 1366x650, 1366x768, 1440x900, 1920x950, 1024x768, 390x844. pytest 202 passed. outputs/album-3d rebuilt with --cards; scenes/ hashes and timestamps unchanged.
- Not checked: real touch device, real printer, screen reader.

Independent review (gemini-4-neon, fresh session): Pass with minor fixes. Applied all 3 Important + 4 Minor review fixes directly:
- Fixed `#ai-toggle` active state (`button.secondary[aria-pressed="true"]`) overridden by cascade in `album3d.css`.
- Added dark translucent pill backdrop + brighter text to `.toolbar .cue`, `.toolbar .back`, and `.counter` so contrast exceeds WCAG AA over the desk-lamp highlight.
- Stabilized scrollbar width (`overflow-y: scroll`) in the scrolling two-page breakpoint (700-1199px / <640px height) and added `finishFlip` cleanup in `album3d.js` to prevent rapid consecutive page-flip overlap/race conditions.
- Moved `@media (prefers-reduced-motion: reduce)` after `.front-bar`/`.cover` rules and included `.front-bar, .toolbar .back, .cover`.
- Increased `.media .mount` vertical breathing room (`100cqh - 1.4rem`) to eliminate 1-2px top clip of paperclip/washi tape ornaments.
- Expanded `buildAILayer()` ROI padding to `r + 2` (with `Math.max(0, dilate_px)`) for clean 2px outer border on unfeathered masks, and added descriptive `alt` text to printed worksheet images.
Rebuilt preview via `uv run python -m src.album3d --cards` (`outputs/album-3d/scenes/` timestamps unchanged: 2026-12-10 23:34:57); `uv run pytest -q` passed (202 passed). Ready for user visual check before marking Done.

2026-12-11 (Claude Code, dock + mounts pass after user screenshot review; waiting for user visual check):
- Photo controls moved off the album page into .view-dock on the desk. One-screen layout (>= 1200x640): a fixed 4.2rem strip below the book, buttons under the photo page, note under the other page; the contents spread reserves the same strip so page turns stay still. Smaller windows: sticky at the bottom, note floats above the buttons. Do not let a note take part in the layout of the book or the buttons.
- Left page is only place + year, caption, archive line; #still-note removed. Still mode shows no note; 3D shows the required AI disclosure.
- Mounts: GRID_MOUNTS (top tape, brass, clip) and PAGE_MOUNTS, one kind per photo, never mixed (tested).
- Phone pages are clipped sideways during the slide, so the dock no longer moves; leftover slide classes are cleared when the window is widened.
- Headless Edge: 1200x640 to 1920x1080 no scroll, 0 px shift still/AI/3D/status; no card mount touches a neighbour or year label (also 1024x768, 390x844); print 8 / 1 A4 pages; page-turn geometry 0 px (text antialiasing differs during the turn). pytest 203 passed; scenes/ hashes unchanged. Not checked: real phone, real printer, screen reader.

Polish pass (dock & grid variety): centered desktop .view-dock buttons (1fr auto 1fr) floating clear of book shadow with crisp elevation highlight/shadow; shortened AI legend items to concise essentials; replaced periodic 4-column grid mounts with checkerboard-shuffled planGridMounts() using 6 vintage washi tape colors (kraft/sage/terracotta/gold/slate/rose) + slight random tape tilt so no horizontal/vertical neighbors repeat. Rebuilt via --cards; tests/test_album3d.py 26 passed.

2026-12-11 (Claude Code, dock refinement after user feedback; album3d.css only; waiting for user visual check): dock is now a bookcloth tray with the buttons, and a paper slip with the note centred under it. From 960x640 the slip has its own reserved line below the buttons (one line of text, never covers the book; do not move it back beside the buttons); smaller windows keep it above the sticky buttons. Book shadow tightened; buttons start 30 px below the page (16 px clear of the hardcover). Grid mounts and tape colours untouched. Book min height 29 -> 27.3rem, which also removes a 4 px overflow at 1200x640. Headless Edge (file://): centre offset 0 px and 0 px shift still/AI/3D at 1200x640, 1366x768, 1440x900, 1920x1080, 1024x768, 390x844; no vertical overflow on the five desktop sizes (photo spread); print 8 / 1 A4 pages; pytest 203 passed; scenes/ hashes unchanged.

2026-12-11 (Claude Code, note card restyle after user feedback; album3d.css only; waiting for user visual check): the note below the dock is a dark walnut card again (rgba(24,14,7,.92), thin gold border, 1rem corners, cream 20 px text, cream rim on the swatches) instead of the paper slip. On one-screen layouts the card is 36 px tall and uses 4 px of the desk's bottom padding, so the book height and dock are unchanged. Headless Edge (file://): button centre offset 0 px, 0 px shift still/AI/3D, no vertical overflow at 1200x640, 1366x768, 1440x900, 1920x1080, 1024x768; 390x844 keeps the sticky dock with the card above it; worksheet prints on 1 A4 page; pytest 203 passed; scenes/ hashes unchanged.

Removed redundant 3D #ai-note text block per owner decision (AI disclosure handled by AI 處理範圍 toggle + 2-line dark card legend); styled #walk-out as archival paper pill with return icon; kept 2-line stacked AI legend on right of centered bookcloth dock. Rebuilt via --cards.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Completed USR 12/19 final polish for the interactive 3D reminiscence album (T-20):
- AI transparency view toggle (AC #1): `src/album3d.py` writes per-photo `dilate_px` into `data.js`; `album3d.js` computes pixel-exact elliptical dilation (`dilateEllipse()`, verified against `src/common/masks.py::dilate_person_mask` in pytest) directly from the existing `scenes/<id>.js` T-21 `person` alpha and overlays original person pixels vs. M4 LaMa-inpainted region on `#still` without rebuilding formal `outputs/album-3d/scenes/`.
- Distinct front-page labels (AC #2): updated factual Traditional Chinese `place` labels in `samples/{golden,kensei-bike,kensei-veranda}/album.json` so all 8 showcase cards are distinct (tested).
- Clean A4 `@media print` worksheets (AC #3): decoupled from `style.css` print rules via `#print-sheets` (8 A4 pages from contents, 1 A4 page from a photo page; still image, archive facts + source URL, questions, ruled lines, and 陪伴 3 不).
- Centered floating desk dock & zero-shift switching (AC #5): removed user-facing camera range slider and redundant 3D `#ai-note` text block per owner decision; moved photo controls off the paper page into a centered bookcloth-green floating dock (`走進照片` / archival paper `↩ 回到原照片` + `AI 處理範圍`) with the 2-line dark gold-bordered AI legend card to its right (0 px layout jump; sticky on narrow/mobile screens).
- Viewport-fitted book, vintage desk, zero page-turn shift & non-repeating mounts (AC #6–#8): uniform viewport-fitted two-page desktop book with warm walnut desk-lamp backdrop, zero stationary-page shift on flips (plus `finishFlip` rapid-flip cleanup), and single-kind vintage mounts (6-color checkerboard-shuffled washi tape, embossed brass corners, paperclip) with zero CSS filters on photo/canvas pixels.
- Docs & verification (AC #4): updated `docs/spec.md`, `docs/decisions.md`, and `tests/test_album3d.py`; rebuilt preview via `uv run python -m src.album3d --cards` (`outputs/album-3d/scenes/` untouched); independent review passed and findings resolved; user visually verified preview; `uv run pytest -q` passed (203 passed).
- Follow-up / untested environments: real touch device, physical printer, and screen reader were not tested directly.
<!-- SECTION:FINAL_SUMMARY:END -->
