---
id: T-04
title: M2 Depth
status: Done
assignee:
  - '@MarginalpersonQQ'
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-30T16:49:40Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-03
references:
  - docs/spec.md
priority: high
ordinal: 4000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Depth Pro by default, Depth Anything V2 fallback with percentile mapping. See docs/spec.md M2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 depth.npy and K.json for golden meet docs/interfaces.md
- [x] #2 A depth preview PNG is linked in the task notes and looks plausible
- [x] #3 uv sync works from a fresh clone on the lab GPU server and torch sees the GPU (moved from T-01)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. uv add depth-pro (git) + transformers; weights in checkpoints/depth_pro.pt
2. src/m2_depth.py: depthpro path (fp16, restored.png, K from focallength_px) and depth_anything_v2 fallback (2/98 percentile in inverse depth, K from fov_deg)
3. Free model, append_meta, I/O via src/common/io.py
4. tests/test_m2.py: mapping + K unit tests, golden contract test
5. Run on golden (GPU 0, 2080 Ti), write depth preview PNG, record GPU + runtime
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01 (@MarginalpersonQQ, lab GPU server):
- src/m2_depth.py: depthpro (default) and depth_anything_v2 fallback (Depth-Anything-V2-Small-hf via transformers; 2/98 percentile mapping in inverse depth to [near_m, far_m]; K from fov_deg). Both free the model (del in the caller + gc.collect + torch.cuda.empty_cache; verified ~8 MiB left allocated after run). I/O via src/common/io.py; K.json written with json (io.py has no JSON helper). append_meta: model apple/ml-depth-pro, version 0.1 (git 9e65e4d).
- Deps: uv add depth-pro (git, locked at 9e65e4d) + transformers. Weights: checkpoints/depth_pro.pt (1.9 GB, gitignored), downloaded from https://ml-site.cdn-apple.com/models/depth-pro/depth_pro.pt. Path resolved from repo root, so run.py works from any cwd. DAv2 weights download from Hugging Face on first use.
- Golden (1536x1000): Depth Pro fp16 on RTX 2080 Ti (11 GB), 15.5 s incl. model load, peak ~7 GB VRAM. fx = fy = 2276.7 px (HFOV ~37 deg), depth p2/p50/p98 = 5.60/10.43/16.32 m, min 3.17 m. DAv2 fallback: 19 s incl. first download, depth in [1.5, 15] m, fx = 1475 (55 deg).
- Depth preview (not in git): outputs/depth_preview/golden.png (Depth Pro), outputs/depth_preview/golden_dav2.png (fallback); regenerate with `uv run python -m src.m2_depth <id>`. Plausible: ground gradient near->far, people and cart in front of the shopfront, pole in front, shop interior farthest.
- AC3: fresh git clone + this pyproject.toml/uv.lock, `uv sync --frozen` -> torch 2.14.1+cu130, cuda available on RTX 2080 Ti (driver 580, CUDA 13.0).
- Lab server tip: set CUDA_DEVICE_ORDER=PCI_BUS_ID with CUDA_VISIBLE_DEVICES, otherwise CUDA index 0 is the RTX 3090 (fastest-first), not nvidia-smi index 0.
- tests/test_m2.py: mapping (range, monotonic, linear in 1/depth, degenerate), K from FOV, depthpro K, depth checks, unknown model, golden contract (skips without photos/golden/depth.npy). uv run pytest -q: 66 passed.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T08:45:02Z

---

How to start (verify against the upstream README before relying on it):
- Depth Pro is not on PyPI: uv add 'depth-pro @ git+https://github.com/apple/ml-depth-pro'. Weights: run its get_pretrained_models.sh, which saves checkpoints/depth_pro.pt (checkpoints/ is gitignored).
- Usage: model, transform = depth_pro.create_model_and_transforms(device=..., precision=torch.half); image, _, f_px = depth_pro.load_rgb(photo_dir/'restored.png'); pred = model.infer(transform(image), f_px=f_px); depth = pred['depth'] (metres), focal = pred['focallength_px'].
- K.json: fx = fy = focallength_px, cx = W/2, cy = H/2, source 'depthpro'. Feed restored.png, not original.png, so K matches restored.png.
- Fallback Depth Anything V2 (m2.model: depth_anything_v2): transformers pipeline 'depth-estimation' with a depth-anything/Depth-Anything-V2-*-hf model; its output is relative inverse depth, map it with the percentile rule in spec M2.
- Run on the lab GPU; free the model at the end of run().

---

created: 2026-11-30T08:58:52Z

---

Needs samples/golden/ from T-02 before you can run or test this module.

---

created: 2026-11-30T09:23:20Z

---

2026-11-30: samples/golden/ is on main once PR #3 merges; the 'needs golden' note above no longer applies.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
M2 implemented in src/m2_depth.py: Depth Pro (default, fp16 on GPU, K from estimated focal length) and Depth Anything V2 Small fallback (2/98 percentile mapping in inverse depth, K from fov_deg). Model freed after run (verified). Golden on RTX 2080 Ti: 15.5 s, fx 2277 px, depth 5.6-16.3 m (p2-p98); preview outputs/depth_preview/golden.png looks plausible. Added tests/test_m2.py (66 passed total) and deps depth-pro (git 9e65e4d) + transformers. Fresh-clone uv sync --frozen verified with GPU. Branch feat/T-04-depth is based on feat/T-03-prepare; rebase on main after T-03 merges.
<!-- SECTION:FINAL_SUMMARY:END -->
