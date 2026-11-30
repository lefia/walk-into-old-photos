---
id: T-01
title: 'Repo skeleton: run.py, src/common, config, uv project'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T06:30:16Z'
updated_date: '2026-11-30T09:23:20Z'
labels:
  - integration
milestone: m-0
dependencies: []
references:
  - docs/interfaces.md
priority: high
ordinal: 1000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Create run.py (CLI chaining M1..M6, --photo/--all/--mode/--only), src/common/io.py and masks.py, configs/default.yaml, a uv project (pyproject.toml with requires-python >=3.10, uv.lock committed; torch as a lower bound, not an exact pin, so Colab can keep its CUDA torch), pytest as a dev dependency (uv add --dev pytest). See docs/interfaces.md for signatures and config schema.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 run.py copies samples/<id>/ into photos/<id>/ and refuses a missing or invalid source.json
- [x] #2 uv run python run.py --photo golden --only m1 runs (M1 may be a stub)
- [x] #3 uv run pytest runs
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. uv project (hatchling, package src), core deps only: numpy, opencv-python-headless, pillow, pyyaml, numba, imageio-ffmpeg, torch lower bound; pytest dev.
2. configs/default.yaml exactly as docs/interfaces.md.
3. src/common: io.py (signatures from interfaces), masks.py, config.py (load + deep-merge samples/<id>/config.yaml).
4. run.py: --photo/--all/--mode/--only; copies samples/<id>/ to photos/<id>/, validates source.json (PD/CC0/CC BY), runs modules lazily, --all collects videos into outputs/videos/.
5. Module stubs m2..m6 raising NotImplementedError naming their task; m1 minimal working (resize, RGB, crop to /8) so --only m1 runs.
6. Tests with a synthetic sample (no photo needed): run.py checks, io round-trips, masks, config merge, m1 shape rules.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Done on branch claude/project-thread-qezewy (2026-11-30, cloud container, no GPU):
- pyproject.toml (hatchling, package 'src') + uv.lock. Core deps only: numpy, opencv-python-headless, pillow, pyyaml, numba, imageio-ffmpeg, torch>=2.1 (lower bound). pytest is a dev dep. Module-specific packages (ultralytics, simple-lama-inpainting, Depth Pro from git, diffusers) are left to their tasks: add them with uv add in T-04/T-05/T-06/T-17. Heads-up: simple-lama-inpainting has historically pinned old pillow/numpy; check the lock resolves when T-06 adds it.
- configs/default.yaml copied verbatim from docs/interfaces.md.
- src/common: io.py (interfaces signatures; load_rgb handles gray/RGBA/16-bit), masks.py (dilate_person_mask), config.py (load_config + deep_merge with samples/<id>/config.yaml).
- run.py: --photo/--all/--mode/--only (comma list). Validates source.json keys and licence (PD/CC0/CC BY, per T-18), copies original.png, source.json, motion_mask.png, config.yaml, album.json into photos/<id>/. Dynamic mode without motion_mask.png is refused. --all keeps going on failure and copies out_<mode>.mp4 to outputs/videos/<id>_<mode>.mp4.
- Modules: m1 minimal working (resize, RGB, crop to /8, optional denoise); m2..m6 are stubs that raise NotImplementedError naming their task; m6 also has a render_frames stub.
- tests/: 22 tests on a synthetic sample (run.py checks, io round-trips, masks, config merge, m1 shape rules). uv run pytest: 22 passed.
Open: AC2 verified only on a synthetic sample because samples/golden/ does not exist yet (T-02); the container cannot reach Wikimedia. AC4: uv sync verified here (Python 3.13); the Colab command uv pip install --system -e . is not yet tested.

2026-11-30 follow-up after the agy review (review file kept local, not committed, per the 11/27 decision): fixed H1 (raw motion_mask.png copied only when M5 runs, so M5's output is not clobbered; stale config.yaml/album.json removed), H2 (source.json fields must be non-empty text, year may be int; bad types give InputError), M1 (imdecode/imencode for non-ASCII Windows paths), M2 (alpha handling: transparent = white for photos, 0 for masks; 1/2-channel images), M3 (--only validated before photos/ is touched; empty --only rejected; M5 mask check applies with --only), M4 (bad config.yaml -> InputError), M5 (denoise in BGR; <8 px rejected), L2 (--all skips ./_ folders, copies video only when m6 ran), L3 (append_meta mkdir, ndim check, render_frames annotation). Not done: H3 (Colab install, now fallback only; AC4 targets the lab server), L1 (CUDA torch on Linux is wanted on the lab server), L4 (test helper imports, revisit in T-08). Tests: 57 passed.

2026-11-30: AC2 verified on the real golden sample (Kensei-cho, 2570x1673 gray): run.py --photo golden --only m1 exit 0, restored.png 1536x1000; pytest 57 passed (Lefia's PC, Windows).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Repo skeleton: run.py (copy samples -> photos, source.json check, --only/--all), src/common (io, masks, config), configs/default.yaml, uv project + lock, M1 implemented, M2-M6 stubs, 57 tests. Verified on Lefia's PC with the real golden sample (--only m1 exit 0, restored.png 1536x1000, pytest 57 passed). The lab-server uv sync check moved to T-04 (first GPU module), so module work is not blocked on server access.
<!-- SECTION:FINAL_SUMMARY:END -->
