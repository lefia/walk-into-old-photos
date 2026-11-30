---
id: T-04
title: M2 Depth
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-30T09:23:20Z'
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
- [ ] #1 depth.npy and K.json for golden meet docs/interfaces.md
- [ ] #2 A depth preview PNG is linked in the task notes and looks plausible
- [ ] #3 uv sync works from a fresh clone on the lab GPU server and torch sees the GPU (moved from T-01)
<!-- AC:END -->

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
