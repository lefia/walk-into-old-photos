# Tasks

Work is split by **task**, not by person. Anyone (or their AI agent) can pick up any task.
The goal is a working result and a report, not equal workload.

## How to use this file

1. Pick the first `todo` task whose dependencies are `done`. Set it to `doing` and put your name in
   "Last worked by".
2. A task is `done` only when every item in "Done when" is true. If you stop before that, set it back
   to `todo` (or `blocked`) and write **what is missing** in the Handoff notes below. The next person
   starts from there; nobody waits for you.
3. Never delete someone else's notes. Add a dated line.

Status: `todo` · `doing` · `blocked` · `done`

## Task board

| ID | Task | Depends on | Done when | Status | Last worked by |
| --- | --- | --- | --- | --- | --- |
| T1 | Repo skeleton: `run.py`, `src/common/io.py`, `src/common/masks.py`, `configs/default.yaml`, `requirements.txt`, `pytest` setup | — | `python run.py --photo golden --only m1` runs (even if M1 is a stub); `pytest` runs | todo | |
| T2 | Collect public old photos | — | `samples/golden/` + 9–14 more `samples/<id>/` with `original.png` and valid `source.json`; at least 3 have trees/water/sky and a `motion_mask.png` | todo | |
| T3 | M1 Prepare | T1, T2 | `restored.png` for golden meets `docs/interfaces.md`; tests pass | todo | |
| T4 | M2 Depth (Depth Pro + Depth Anything V2 fallback) | T3 | `depth.npy`, `K.json` for golden; depth map looks plausible (save a preview PNG in the notes) | todo | |
| T5 | M3 Segment (YOLOv8-seg + SAM 2 refine) | T3 | `person_alpha.png` for golden; person fully covered, edges soft | todo | |
| T6 | M4 Inpaint (LaMa + depth fill) | T4, T5 | `bg_rgb.png`, `bg_depth.npy` for golden; no visible person ghost | todo | |
| T7 | M6 Camera + compositing, 25d mode | T6 | `out_25d.mp4` for golden; acceptance criteria 1 and 3 in `docs/spec.md` pass | todo | |
| T8 | Tests: contract + person-region + git-tracking checks | T1 | `tests/` covers every item in `tests/README.md`; runs green on golden once T7 is done | todo | |
| T9 | Batch run: all photos in 25d | T7 | `outputs/videos/<id>_25d.mp4` for ≥ 6 (target 10–15) photos; bad ones listed in notes | todo | |
| T10 | M5 procedural motion + dynamic mode | T7 | `out_dynamic.mp4` with AI label for 2–3 photos; outside `motion_mask` bitwise static | todo | |
| T11 | USR Chinese write-up + AI-use statement + photo credits | T9 | Document covers 問題緣起, 創作理念, 因應策略, 實施方式, 預期成果; submitted by 2026-12-04 | todo | |
| T12 | Exp 2: NYU Depth V2 aging study | — | Table of AbsRel and δ<1.25 for clean vs aged (and per aging type), two models | todo | |
| T13 | Exp 1: three-version comparison | T9 (T10, T17 if available) | Table of ArcFace mean/min, person-region change, RAFT warping error for each version | todo | |
| T14 | Course report + slides (English) | T13, T12 | Report and slides ready for the final presentation | todo | |
| T15 | Demo page: grid of before/after videos | T9 | `outputs/demo/index.html` plays each video next to its original, with credits | todo | |
| T16 | SVD license check vs competition IP clause | — | One paragraph in notes: allowed or not, with links | todo | Lefia |
| T17 | M5 with SVD + Exp 1(a) baseline | T10, T16 | SVD background motion for 2–3 photos; full-generative baseline videos for Exp 1(a); GPU type and units used noted | todo | |

## Milestones

| Date | Gate |
| --- | --- |
| 2026-11-29 (Sun) | T1–T7 done: one command makes `out_25d.mp4` for golden |
| 2026-12-02 (Wed) night | T9 done (≥ 6 videos); T10 and T17 if possible |
| 2026-12-03 (Thu) | Code freeze; T11 final |
| 2026-12-04 (Fri) | USR submission |
| 2026-12-10 | T12, T13 done |
| TBD | Course final presentation (T14) |

## Handoff notes

Add a dated line under the task: what you did, what is missing, where you got stuck.

### T1
### T2
### T3
### T4
### T5
### T6
### T7
### T8
### T9
### T10
### T11
### T12
### T13
### T14
### T15
### T16
### T17

## Interface change proposals

Propose any change to `docs/interfaces.md` here first. Lefia approves or rejects; then update
`docs/interfaces.md`, `configs/default.yaml`, `tests/`, and `docs/decisions.md` together.

| Date | Proposed by | Change | Status |
| --- | --- | --- | --- |
