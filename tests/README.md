# Tests (written in task T-08)

Run on `photos/golden/` (inputs copied from `samples/golden/` by `run.py`). Check:

- every file in `docs/interfaces.md`: exists, dtype, shape (H, W) = `restored.png`, value range, units
- `restored.png`: H and W multiples of 8, long side ≤ 1536
- `bg_depth.npy >= depth.npy` where `person_alpha >= 128`; equal outside the dilated mask
- `motion_mask.png` has no overlap with `dilate_person_mask(person_alpha, m4.dilate_px)`
- `bg_frames/` where `motion_mask == 0` is bitwise equal to `bg_rgb.png`
- person-region test (`docs/spec.md` §7 criterion 3): forward warp with `H_i`, core = warped alpha
  `>= 250` eroded 5 px, mean abs diff < 3 (0–255 units) on `render_frames()` output; skipped if no person
- `poses.npy[0]` is identity; `poses.npy` shape (N, 4, 4)
- `run.py` refuses a sample with a missing or invalid `source.json` (done in T-01: `tests/test_run.py`)
- git tracks nothing under `photos/`, `outputs/`, `weights/`, and no `*.mp4|*.pt|*.pth|*.ckpt|*.safetensors|*.onnx`
