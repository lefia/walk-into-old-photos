---
id: T-02
title: Collect public old photos
status: Done
assignee:
  - '@Lefia'
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-12-01T14:57:49Z'
labels:
  - data
milestone: m-0
dependencies: []
references:
  - docs/interfaces.md
priority: high
ordinal: 2000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Find 10-15 public-domain or openly licensed old photos with people (Wikimedia Commons, Library of Congress, Smithsonian Open Access). Prefer outdoor scenes with trees, water or sky. No code needed. See docs/spec.md section 3 and the source.json schema in docs/interfaces.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 samples/golden/ has original.png and a valid source.json
- [x] #2 9-14 more samples/<id>/ folders, each with original.png and source.json
- [x] #3 At least 3 photos have trees/water/sky and a hand-drawn motion_mask.png
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-30: golden added (Lee Huo-tseng, Buying vegetables at Kensei-cho, Taihoku, 1938-1942, public domain, Wikimedia Commons). original.png kept as 8-bit grayscale, pixel-identical to the Commons JPG. M1 output 1536x1000. Still needed: AC2 (9-14 more photos) and AC3 (3 motion masks).

2026-11-30: added 10 more samples from Wikimedia Commons, all public domain: taihei-restaurant, market-entrance, kensei-children, kensei-bike, kensei-veranda (Lee Huo-tseng 1938-1942); taroko-gorge (1934), peng-family (1943) (Peng Ruilin); nano-school (Taiwan photo album 1933-1937, author unknown); taroko-field-trip (before 1945, unknown); river-fishermen (SAS Scandinavian Airlines promo photo, 1961, Commons tag PD). Pure-gray RGB JPGs saved as 8-bit L PNG (pixel-identical); sepia ones kept RGB. nano-school downscaled from 3701x2615 to 2560x1809 (18 MB PNG); all others are full resolution. M1 runs on kensei-bike, taroko-gorge, nano-school. Outdoor scenery for AC3 masks: river-fishermen (water, sky), taroko-gorge and taroko-field-trip (cliffs, trees). Still needed: AC3 (3 motion_mask.png).

2026-12-01: AC3 done. Lefia hand-drew motion_mask.png in Procreate for river-fishermen (white = river surface + sky, 51%), taroko-gorge (white = bright sky under the tree branch, 4.8%) and taroko-field-trip (white = small sky patch above the tunnel, 0.6%). Net, people, ducks, banks, trees, mountains and bridge cables are black: M5 translates texture uniformly, so solid objects would ghost. Exports thresholded at 128 to single-channel 0/255, same size as original.png. taroko-field-trip has very little sky, so its dynamic effect will be subtle; river-fishermen is the main dynamic demo.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T07:24:59Z

---

2026-11-30: licences now PD / CC0 / CC BY only (no CC BY-SA, no NC). Prefer Taiwanese photos where PD/CC0 exists; expect half a day+ to find enough with people outdoors; fill the rest from other archives.

---

created: 2026-11-30T08:58:52Z

---

2026-11-30 BLOCKER: samples/golden/ does not exist yet, and every module task (T-03 to T-07) and the tests run on it. Add the golden photo first (original.png + source.json, PD/CC0/CC BY, a person outdoors), commit it, then collect the rest. Without it: run.py --photo golden fails with 'no sample folder ... (added by backlog task T-02)'.

---

created: 2026-11-30T09:23:20Z

---

2026-11-30: golden is in (PR #3). It no longer blocks module work: T-03 now depends on T-01 only, and T-02 moved to T-09 (batch run needs all photos). Keep collecting the other photos here.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Collected golden + 10 public-domain samples with source.json and album.json; added hand-drawn motion_mask.png for river-fishermen, taroko-gorge and taroko-field-trip. pytest: 99 passed, 6 skipped.
<!-- SECTION:FINAL_SUMMARY:END -->
