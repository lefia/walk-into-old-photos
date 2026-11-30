# Decisions

One line of context per decision. Newest first. Agents: do not reverse these without asking the team.

| Date | Decision | Why |
| --- | --- | --- |
| 2026-11-30 | **Reminiscence album back in scope (P0)** as a static page (T-15): facts and credits from `source.json` + optional `album.json`, open prompt questions for carers, no invented story text; new optional input `album.json` (T-18) | Without an elder-facing use, "photo → 2.5D video" barely connects to the USR theme; prompt questions give the reminiscence use without putting words in elders' mouths (keeps the 2026-11-26 authenticity reason) |
| 2026-11-27 | Use uv (`pyproject.toml` + `uv.lock`) instead of pip + `requirements.txt` | One lock file gives everyone the same versions; fast installs; `uv run` needs no manual venv activation |
| 2026-11-27 | Tasks move from `TASKS.md` to Backlog.md (`backlog/tasks/`, one file per task, edited only via the CLI); applied review files removed | Specs stay stable while task status changes; per-task files avoid edit conflicts; web board for humans, CLI for agents |
| 2026-11-27 | SAM 2 (via ultralytics) back in M3 by default; SVD back as the preferred M5 method (procedural stays as fallback); Real-ESRGAN stays P2 | Lefia has ~200 Colab compute units (Google AI Pro), so GPU is not the bottleneck; both are a few lines with ultralytics / diffusers |
| 2026-11-27 | **Scope simplified**: public-domain / openly licensed photos only; no user study, no private photos, no audio/stories, ~~no memory book~~ (album back 2026-11-30, see top row) (old M0 and M7 removed); `consent.json` replaced by `source.json` | Keep the architecture as simple as possible and doable from online resources in 7 days |
| 2026-11-27 | Work is organized by task in `TASKS.md` (Done when + Handoff notes), not by person | Anyone or their agent can pick up unfinished work; no waiting on individuals |
| 2026-11-27 | Exp 1(a) full-generative baseline is allowed to send whole public photos (with people) to SVD, in `eval/` only | It exists to show that full generation changes faces; public photos remove the consent problem |
| 2026-11-27 | ~~M3 MVP = YOLOv8-seg only; SAM 2, Real-ESRGAN, SVD are P2~~ Superseded the same day (see top row) | Fewer models to install before 12/04 |
| 2026-11-27 | M5 procedural motion uses one flow vector `m5.flow_px` for the whole mask; `motion_mask` may be any size and M5 resizes it and removes overlap with the person | Fixes the undefined per-region direction and the golden-mask size problem from the agy review (H2, H4) |
| 2026-11-27 | `camera.json` is output only; per-photo camera changes go in `samples/<id>/config.yaml` | Removes the ambiguous hand-placed camera.json (agy review H3) |
| 2026-11-27 | Person-region core mask uses warped alpha `>= 250` (not `== 255`); `zoom_factor` default 1.08 | Feathered alpha may never reach 255; 1.06 left small edge holes on pan/orbit (agy review) |
| 2026-11-27 | Changes to `docs/interfaces.md` are first proposed in `TASKS.md` and approved by the integration owner (Lefia) | Five people and their agents share one contract; silent edits break other modules |
| 2026-11-27 | Acceptance test 3 compares each frame to `restored.png` warped forward by `H_i`, inside the warped `person_alpha == 255` core eroded 5 px; no inverse warp | Same resampling as M6, so the pre-encode error is ≈ 0 and the test isolates real person changes instead of double-interpolation error |
| 2026-11-27 | M6 renders with `K_out` (focal × `zoom_factor`, default 1.08) instead of a post-hoc crop/zoom | Keeps `H_i = K_out (R_i + t_i nᵀ / d) K⁻¹` exact, so the person test and the warp agree |
| 2026-11-27 | M6 uses OpenCV axes (`+X` right, `+Y` down, `+Z` forward), `X_i = R_i X_0 + t_i`, person plane `nᵀX_0 = d` with `d` = person median depth | One convention across code, `poses.npy`, tests, and report; scene-median reference depth blew up on far backgrounds |
| 2026-11-27 | M6 background z-buffer is a thin `numba` CPU rasterizer on a stride-2 mesh; triangles with depth ratio > 1.15 (tunable starting value) are dropped | Same behaviour on Windows and Colab, no OpenGL/EGL setup; K[R\|t], projection, and homography stay hand-written NumPy |
| 2026-11-27 | M2 fallback maps 2nd/98th-percentile disparity linearly in inverse depth to [1.5, 15] m, independent of M3 | Removes the M3 dependency (M2 and M3 run in parallel) and the negative-depth / divide-by-zero cases of the old `1/(a·disp+b)` fit |
| 2026-11-27 | MVP M1 = resize (+ optional denoise); Real-ESRGAN P2; BOPBL, face restoration, colorization out of scope; M4 uses `simple-lama-inpainting` | BOPBL and original LaMa have heavy dependency conflicts; too risky before 12/04 |
| 2026-11-27 | `restored.png` H and W are multiples of 8 (crop ≤ 7 px bottom/right) | Satisfies H.264 yuv420p and LaMa without M6 cropping that would shift intrinsics |
| 2026-11-27 | M5 uses inward-only feathering; procedural flow fallback is built before SVD; SVD only after the license check (owner Lefia) | Guarantees bitwise-identical pixels outside `motion_mask`; dynamic mode survives if SVD is blocked legally or by VRAM |
| 2026-11-27 | `samples/<id>/` holds public inputs only (golden is one of them); all run outputs go to `photos/<id>/` | Keeps generated files out of git and gives every module one place to read and write |
| 2026-11-27 | ~~MVP gate on 12/02 night: floor 6–8 photos, target 10–15; Lonappan helps write `tests/` 11/27–11/29~~ Superseded: floor 6 public photos, tests are task T8 | Photo collection with consent and family-checked text is the slowest path; tests were unowned |
| 2026-11-26 | MVP is 2.5D mode; dynamic mode only on 2–3 showcase photos before 12/4 | 8 days to the USR deadline; 2.5D avoids SVD's VRAM and license risk; each M1–M4 model fits in 16 GB T4 when unloaded between modules |
| 2026-11-26 | Person layer uses a planar homography, not the depth mesh | A per-pixel depth mesh bends faces; a plane keeps the face rigid and is exactly the course's K[R\|t] + homography material |
| 2026-11-26 | SVD output is composited back only inside `motion_mask` | SVD takes no mask; generating then masking guarantees the person region is untouched |
| 2026-11-26 | Face restoration (GFPGAN/CodeFormer) not used (out of scope since 2026-11-27) | These models change identity |
| 2026-11-26 | ~~Story text is the elder's own words~~ Superseded 2026-11-27: no stories or memory book | Reminiscence value depends on authenticity; avoids putting words in elders' mouths |
| 2026-11-26 | Fixed file contract in `docs/interfaces.md`, one file per module | Five people (and their agents) work in parallel without waiting on each other |
| 2026-11-26 | English for code and docs; Chinese for competition write-up | Two teammates don't read Chinese; competition requires Chinese |
| 2026-11-09 | Hybrid design: geometric camera + generative background, face never generated | Full video generation changes faces and invents scenes (deepfake risk); pure 2.5D looks static |
