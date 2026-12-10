---
id: T-17
title: 'Exp 1(a): full-generative SVD baseline (eval only)'
status: To Do
assignee:
  - '@Lefia'
created_date: '2026-11-27T06:30:40Z'
updated_date: '2026-12-10T09:32:51Z'
due_date: '2026-12-13'
labels:
  - module
milestone: m-2
dependencies:
  - T-10
  - T-16
references:
  - docs/spec.md
priority: medium
ordinal: 17000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Produce full-generative baseline videos for Exp 1(a) on public photos in eval/ using Stable Video Diffusion img2vid-xt. Product pipeline M5 stays procedural (see docs/decisions.md 2026-12-10); SVD is not added to src/m5_motion.py. Lab GPU server (RTX 3090 24 GB preferred; >= 16 GB with enable_model_cpu_offload) or Colab fallback. See docs/spec.md section 6.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Script in eval/ generates full-generative SVD baseline videos for Exp 1(a) on public samples with fixed seed
- [ ] #2 Full-generative baseline videos exist for the evaluation photo set (gitignored under outputs/)
- [ ] #3 GPU type, VRAM, resolution, and runtime are recorded in the task notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-10 (@Lefia): Scoped to Exp 1(a) baseline in eval/ only; product M5 remains procedural to avoid Stability AI license issues for USR and save time before the 2026-12-16 course presentation.

2026-12-10 (license boundary from T-16 & Opus 5.5 review): SVD (Stability AI Community License) videos and insightface weights are strictly restricted to CV course evaluation in eval/ on public photos and MUST NOT be included in USR competition deliverables.

2026-12-10 (code ready, NOT run: needs a CUDA GPU): eval/exp1_svd_baseline.py. Checks source.json licence and the M2 model of photos/<id>/ for every photo before loading SVD; seed, motion bucket, frames, fps, crf and max side come from configs/default.yaml; VRAM plan from free VRAM (>= 22 GiB direct, 14-22 offload, < 14 offload + forward chunking). Verified locally: --help, licence/M2 refusal, clean no-GPU error, unit tests in tests/test_eval.py. The model download and generation itself are untested until the lab run.

Lab GPU commands (repo root):
```bash
uv sync --group eval
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=<id>   # check nvidia-smi; RTX 3090 preferred
# official depth first (Depth Pro on 9 photos, DAv2 on taroko-gorge + market-entrance)
uv run python run.py --all --mode 25d
for p in river-fishermen taroko-gorge taroko-field-trip; do uv run python run.py --photo $p --mode dynamic; done
# smoke test: one photo
uv run --group eval python -m eval.exp1_svd_baseline --photos golden
# full run: 8 showcase photos, or --all for 11
uv run --group eval python -m eval.exp1_svd_baseline --all
```
Out of memory: add --cpu-offload --decode-chunk-size 2. If Hugging Face answers 401/403, accept the model licence on its page and run 'uv run hf auth login'. For AC #3 copy GPU, VRAM, svd_size and seconds from outputs/eval/exp1a_svd/run_meta.json.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-01T09:07:00Z

---

Assigned 2026-12-01 (Lefia): last priority, only if time allows and T-16 clears the licence.

---
<!-- COMMENTS:END -->
