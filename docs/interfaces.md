# Interfaces (file contract)

Every module reads and writes only files inside the `photo_dir` it is given (`photos/<id>/`).
Tests in `tests/` check this contract on `photos/golden/`. To change it, follow rule 2 in
`AGENTS.md`: propose as a Backlog task labelled `interface-change`, get approval from the integration owner (Lefia), then update this
file, `configs/default.yaml`, `tests/`, and `docs/decisions.md` in the same change.

## Inputs: `samples/<id>/` (committed, public photos only)

| File | Required | Notes |
| --- | --- | --- |
| `original.png` | yes | Any size, any mode (gray / RGB / RGBA). M1 normalizes it. |
| `source.json` | yes | Where the photo came from and its license (schema below). |
| `motion_mask.png` | dynamic mode only | uint8, 0 or 255, any size (M5 resizes, nearest). 255 = may move. |
| `config.yaml` | no | Per-photo overrides, deep-merged over `configs/default.yaml`. |
| `album.json` | no | Album facts and prompt questions (schema below). Read only by `src/album3d.py`. |
| `album.en.json` | no | English album facts and prompt questions (schema below). Read only by `src/album3d.py`. |

`python run.py --photo <id>` copies these into `photos/<id>/` (gitignored) and runs there.
No module writes into `samples/`.

### source.json

```json
{
  "title": "Family picnic by the river",
  "url": "https://commons.wikimedia.org/wiki/File:...",
  "author": "Unknown",
  "year": "c. 1930",
  "license": "Public domain",
  "retrieved": "2026-11-27"
}
```

`license` must be one of: `Public domain`, `CC0`, `CC BY`. Otherwise `run.py` exits
with an error (CC BY-SA is excluded: its share-alike clause conflicts with the competition's
CC BY-NC-SA 4.0 licence on entries). Credit lines in the report and competition entry come from this file.

### album.json (optional)

```json
{
  "place": "淡水河邊",
  "caption": "1930 年代，一家人在河邊野餐。",
  "questions": ["您小時候也會去河邊玩嗎？", "那時候出門野餐都帶些什麼？"]
}
```

All keys optional. `place`, `caption`: str, Traditional Chinese, facts only (no first person, nothing
not supported by the photo or `source.json`). `questions`: list of 2–3 str; missing → default set in
`docs/spec.md` 5.7. Pipeline modules M1–M6 never read this file.

### album.en.json (optional, English, `T-23`)

```json
{
  "place": "Kensei-chō · Vegetable stall",
  "questions": ["If you stood beside this vegetable stall, what sounds do you think you would hear?", "..."]
}
```

Same optional keys and rules as `album.json`, in English: `place`, `caption`: str or null, facts only
(nothing beyond the photo and `source.json`); Japanese-era chō names in Hepburn romanization as in
`source.json` (e.g. `Kensei-chō`); ` · ` separates the place from the subject (shown on two lines in the
contents grid, like `・` in `album.json`). `questions`: list of 2–3 open reminiscence questions, same
three levels as `album.json`; missing → `DEFAULT_QUESTIONS_EN` in `src/album3d.py`. A missing `place` or
`caption` falls back field by field to `album.json` in the viewer (shown tagged `lang="zh-Hant"`).
`src/album3d.py` rejects a `place` / `caption` that is not non-empty text or null, in either file.

## Per-pixel conventions

Color images: RGB uint8 (H, W, 3) PNG. Masks and alpha: single-channel uint8 (H, W) PNG.
Arrays: float32 `.npy`, shape (H, W). H, W are those of `restored.png` for every per-pixel file
below. Read and write only through `src/common/io.py` (bare `cv2.imread`/`imwrite` use BGR).

Shared mask: `dilate_person_mask(person_alpha, radius_px)` in `src/common/masks.py`
= (`person_alpha >= 128`) dilated with an elliptical kernel of radius `radius_px`
(= `cfg["m4"]["dilate_px"]`). M4, M5, and tests all use this function.

"No person" everywhere means: no pixel with `person_alpha >= 128`.

## Files in `photos/<id>/`

| File | Written by | Type / shape | Units / range | Notes |
| --- | --- | --- | --- | --- |
| `restored.png` | M1 | uint8 (H, W, 3) | 0–255 | Long side ≤ 1536; H and W multiples of 8. |
| `depth.npy` | M2 | float32 (H, W) | meters, > 0 | |
| `K.json` | M2 | JSON | pixels | `{"fx", "fy", "cx", "cy", "source": "depthpro" \| "fov"}`, intrinsics of `restored.png`. |
| `person_alpha.png` | M3 | uint8 (H, W) | 0–255 | 255 = person. All-zero allowed. |
| `bg_rgb.png` | M4 | uint8 (H, W, 3) | 0–255 | Person area (dilated) inpainted. |
| `bg_depth.npy` | M4 | float32 (H, W) | meters, > 0 | `>= depth` where `person_alpha >= 128`; `== depth` outside the dilated mask. |
| `motion_mask.png` | M5 | uint8 (H, W) | 0 / 255 | Resized input with the dilated person mask removed. |
| `bg_frames/NNNN.png` | M5 | uint8 (H, W, 3) | 0–255 | `0000` … `N−1`. Where `motion_mask == 0`, bitwise equal to `bg_rgb.png`. |
| `camera.json` | M6 | JSON | meters, radians | Effective settings: `{"path", "frames", "fps", "max_translation_ratio", "max_angle_rad", "zoom_factor", "d_ref"}`. Output only; never read as input. |
| `poses.npy` | M6 | float32 (N, 4, 4) | meters | Camera-from-world, OpenCV axes; frame 0 = identity. |
| `out_25d.mp4` / `out_dynamic.mp4` | M6 | H.264, yuv420p | — | Dynamic video carries the AI label. |
| `meta.json` | all | JSON | — | `{"runs": [{"module": str, "model": str, "version": str, "seed": int \| null, "seconds": float, "timestamp": ISO-8601 str}]}`. Append only via `append_meta()`. |

Outputs collected for sharing go to `outputs/` (gitignored), e.g. `outputs/videos/<id>_25d.mp4`,
`outputs/album-3d/index.html`.

## Function signatures

```python
# src/common/io.py
def load_rgb(path: Path) -> np.ndarray: ...            # uint8 (H, W, 3)
def save_rgb(path: Path, img: np.ndarray) -> None: ...
def load_gray(path: Path) -> np.ndarray: ...           # uint8 (H, W)
def save_gray(path: Path, img: np.ndarray) -> None: ...
def load_npy(path: Path) -> np.ndarray: ...            # float32
def save_npy(path: Path, arr: np.ndarray) -> None: ...
def append_meta(photo_dir: Path, module: str, model: str, version: str,
                seed: int | None, seconds: float) -> None: ...

# src/common/masks.py
def dilate_person_mask(person_alpha: np.ndarray, radius_px: int) -> np.ndarray: ...  # bool (H, W)

# src/mX_name.py (M1–M6)
def run(photo_dir: Path, cfg: dict) -> None: ...

# src/m6_camera.py, also used by tests
def render_frames(photo_dir: Path, cfg: dict) -> np.ndarray: ...  # uint8 (N, H, W, 3), RGB, no label
```

## configs/default.yaml

Modules read only these keys. Adding or renaming a key is an interface change.

```yaml
mode: 25d                  # 25d | dynamic
frames: 25                 # N
fps: 8
m1:
  max_long_side: 1536
  denoise: false
  esrgan: false            # P2
m2:
  model: depthpro          # depthpro | depth_anything_v2
  near_m: 1.5
  far_m: 15.0
  fov_deg: 55
m3:
  yolo_conf: 0.4
  feather_px: 4
  refine: sam2             # sam2 | none
m4:
  dilate_px: 15
m5:
  method: procedural       # procedural | svd
  flow_px: [12, 0]         # [dx, dy] pixels per loop, procedural only
  feather_px: 8
  seed: 0
  svd_motion_bucket_id: 40
  svd_max_side: 1024
camera:
  path: dolly_in           # dolly_in | pan_lr | orbit_small
  max_translation_ratio: 0.03
  max_angle_rad: 0.035
  zoom_factor: 1.08
m6:
  mesh_stride: 2
  depth_break_ratio: 1.15  # tunable starting value
  crf: 18
  label_text: "部分畫面為 AI 生成"
  label_font: ""           # path to a Traditional Chinese font; empty → default font + English label
eval:
  person_diff_threshold: 3 # mean abs diff, 0–255 units, over 3 channels
  core_erode_px: 5
```
