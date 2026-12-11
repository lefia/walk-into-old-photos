# Walk Into Old Photos

Turn a public old photo into a ~3 second video where a virtual camera moves *into* the scene (2.5D
parallax), and optionally the background (water, leaves) comes alive, **without ever sending the
people in the photo to a generative model**. Faces stay exactly as in the original.

Computer Vision final project (Group 3, Fall 2026), also entered in a university social-responsibility
(USR) competition on improving elders' quality of life: old photos are a common starting point for
reminiscence conversations with elders.

**Live demo (interactive 3D album, runs in the browser):** https://lefia.github.io/walk-into-old-photos/

| Original (public domain, 1938–42) | Depth (M2) | Person layer (M3) | Background after inpainting (M4) |
| --- | --- | --- | --- |
| ![original](docs/images/golden-original.jpg) | ![depth](docs/images/golden-depth.jpg) | ![person layer](docs/images/golden-person-layer.jpg) | ![background](docs/images/golden-background-inpainted.jpg) |

## Why

Image-to-video models such as Stable Video Diffusion regenerate every pixel, so the people in an old
photo slowly turn into someone else. For a family looking at a photo of a grandparent, that is the
one thing that must not happen. Our rule: **person pixels are only moved geometrically (a plane
homography), never redrawn.** Only the background holes that open up behind people are filled by an
inpainting model, and the 3D album can show exactly which pixels were AI-filled.

## System framework

```mermaid
flowchart LR
    subgraph IN["samples/ID/ (public photos only)"]
        O["original.png"]
        S["source.json<br/>licence: PD / CC0 / CC BY"]
        MM["motion_mask.png<br/>dynamic mode only"]
    end

    subgraph PIPE["photos/ID/ (working files, not in git)"]
        M1["M1 Prepare<br/>resize, crop to /8"]
        M2["M2 Depth<br/>Depth Pro / Depth Anything V2"]
        M3["M3 Segment<br/>YOLOv8-seg + SAM 2"]
        M4["M4 Inpaint<br/>LaMa + cv2.inpaint"]
        M5["M5 Motion<br/>procedural, dynamic only"]
        M6["M6 Virtual camera<br/>K R t, z-buffer, homography"]
    end

    O --> M1
    S --> M1
    M1 -->|"restored image"| M2
    M1 -->|"restored image"| M3
    M2 -->|"depth, K"| M4
    M3 -->|"person alpha"| M4
    M4 -->|"background RGB + depth"| M6
    M4 -->|"background RGB + depth"| M5
    MM --> M5
    M5 -->|"background frames"| M6
    M3 -->|"person alpha"| M6
    M1 -->|"person layer pixels"| M6
    M6 --> V["out_25d.mp4 / out_dynamic.mp4"]
    M4 --> A3D["3D album (WebGL 2)<br/>same camera model, real time"]
    M3 --> A3D
    V --> EVAL["eval/: Exp 1 faces, Exp 2 depth on aged photos"]
```

`run.py` chains M1 to M6. Each module is one file in `src/` with `run(photo_dir, cfg)`, and modules
talk only through fixed files in `photos/<id>/` (names, dtypes and units in
[`docs/interfaces.md`](docs/interfaces.md)). GPU: M2, M3, M4 and `eval/`. CPU: M1, M5, M6 and the albums.

## Models and algorithms

| Module | What it does | Model / method |
| --- | --- | --- |
| M1 Prepare | Resize to max 1536 px, crop to a multiple of 8 | OpenCV |
| M2 Depth | Metric depth map and focal length → intrinsics `K` | [Depth Pro](https://github.com/apple/ml-depth-pro) (default); [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf) for two photos where Depth Pro fails |
| M3 Segment | Soft person mask `person_alpha` | [YOLOv8x-seg](https://github.com/ultralytics/ultralytics) boxes at 640/1536/2048 px → [SAM 2](https://github.com/facebookresearch/sam2) masks |
| M4 Inpaint | Fill the background behind people, extend depth into the hole | [LaMa](https://github.com/advimman/lama) (big-lama) + `cv2.inpaint` (Telea) for small holes |
| M5 Motion | Make masked background regions move (dynamic mode) | Procedural flow inside a hand-drawn `motion_mask.png`, feathered blend, burned-in "Partly AI-generated" label |
| M6 Virtual camera | Render the camera move and composite | Plain NumPy/OpenCV, see below |

**M6, the core CV part** (`src/m6_camera.py`):

1. Back-project every background pixel: `X = D(u,v) · K⁻¹ [u v 1]ᵀ`, build a triangle mesh (stride 2) and
   cut triangles whose max/min vertex depth ratio exceeds 1.15 (depth edges).
2. Move the camera along a path (dolly-in with smoothstep easing, pan, or small orbit): `X' = R_i X + t_i`.
3. Project with `K_out` (a slight zoom so no border shows) and rasterize with a z-buffer (the only part
   accelerated with `numba`).
4. Treat the people as one plane `nᵀX = d` at their median depth and warp the original person pixels with
   the plane-induced homography `H_i = K_out (R_i + t_i nᵀ / d) K⁻¹` (`cv2.warpPerspective`). A face never
   gets per-pixel depth, so it never stretches or changes.
5. Composite `α · person + (1 − α) · background` and encode H.264.

The [interactive 3D album](https://lefia.github.io/walk-into-old-photos/) (`src/album3d.py`) ports the same
`K[R|t]` mesh and plane homography to WebGL 2, so the mouse or a finger moves the camera in real time.
Its "AI view" highlights the people (original pixels) and the LaMa-filled regions.

| 3D album: walk into the photo | 3D album: AI view (green = original people, orange = AI-filled) | Dynamic mode |
| --- | --- | --- |
| ![album](docs/images/album-walk-in.jpg) | ![ai view](docs/images/album-ai-view.jpg) | ![dynamic](docs/images/river-fishermen-dynamic.jpg) |

## Installation

Needs Python 3.10–3.12 and [uv](https://docs.astral.sh/uv/). Tested on Linux with CUDA (RTX 2080 Ti,
RTX 3090, RTX 5070 Ti) and on Windows CPU-only (slower, Depth Anything V2).

```bash
git clone https://github.com/lefia/walk-into-old-photos.git
cd walk-into-old-photos
uv sync                       # creates .venv from uv.lock
# Depth Pro weights (1.9 GB) are not downloaded automatically:
mkdir -p checkpoints
curl -L -o checkpoints/depth_pro.pt https://ml-site.cdn-apple.com/models/depth-pro/depth_pro.pt
```

YOLOv8-seg, SAM 2, LaMa and Depth Anything V2 weights download on first use. No GPU, or no Depth Pro?
Set `m2.model: depth_anything_v2` in `configs/default.yaml`.

Dynamic mode burns in an AI label. For the Chinese label set `m6.label_font` to a Traditional Chinese
font (e.g. `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`, or `C:/Windows/Fonts/msjh.ttc`);
when it is empty the label is in English.

## Usage

```bash
uv run python run.py --photo golden --mode 25d        # -> photos/golden/out_25d.mp4
uv run python run.py --photo river-fishermen --mode dynamic
uv run python run.py --photo golden --only m4         # re-run one module
uv run python run.py --all --mode 25d                 # all 11 samples -> outputs/videos/
uv run python -m src.album3d                          # 3D album -> outputs/album-3d/index.html
uv run python -m src.album                            # simple printable album -> outputs/album/
uv run pytest -q                                      # tests
```

On a shared multi-GPU machine pick the card with
`CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=<id> uv run ...`.

Experiments (extra dependencies: `uv sync --group eval`):

```bash
uv run --group eval python -m eval.exp1_svd_baseline --all   # Exp 1(a): SVD baseline videos
uv run --group eval python -m eval.exp1_eval --all           # Exp 1: face identity metrics
uv run --group eval python -m eval.exp2_aging --download     # Exp 2: NYU Depth V2 aging study
```

## Experimental results

All 11 input photos are public domain (Wikimedia Commons, Taiwan 1930s–1960s); see `samples/<id>/source.json`.

### Exp 1: do the faces stay the same?

Three versions of the same photo: (a) full generative (Stable Video Diffusion img2vid-xt), (b) our 2.5D,
(c) our dynamic mode. ArcFace (insightface `buffalo_l`) cosine similarity between each tracked face and the
same face in the original, averaged over frames. Person MAE is measured on the person core before video
encoding (0–255 scale).

| Version (11 photos) | ArcFace mean ↑ | Face detection rate ↑ | Person MAE before encoding ↓ |
| --- | --- | --- | --- |
| (a) Full generative (SVD) | 0.213 | 0.545 | n/a |
| **(b) Ours, 2.5D** | **0.948** | **0.976** | **0.000** |

Dynamic subset (3 photos): SVD 0.163, ours 2.5D 0.922, ours dynamic 0.921. With SVD, the walking person in
the golden sample turns into a different person within 3 seconds. After running YOLO at full resolution,
M3 covers 120 of the 122 faces that insightface detects (was 56).

### Exp 2: which depth model survives "old photo" damage?

NYU Depth V2 test split (654 images), with synthetic aging (grayscale, sepia, contrast fade, grain, blur,
scratches, JPEG, and all combined). AbsRel after affine alignment (lower is better):

| Condition | Depth Pro | Depth Anything V2 Small |
| --- | --- | --- |
| Clean | **0.055** | 0.062 |
| Grain | **0.067** | 0.078 |
| Scratches | 0.149 | **0.086** |
| All aging combined | 0.292 | **0.111** |

Depth Pro is more accurate on clean images and gives metric depth plus focal length, so it is our
default; Depth Anything V2 is more robust to heavy damage and is our fallback.

### Runtime

| Step | Hardware | Time |
| --- | --- | --- |
| Full pipeline, one photo (M1–M6, weights cached) | RTX 2080 Ti + CPU | 10–22 s (11 photos in 192 s) |
| SVD baseline, one photo | RTX 5070 Ti, CPU offload | 54–64 s |
| Exp 2, 11,772 depth predictions | RTX 5070 Ti | 35 min |
| 3D album | any browser with WebGL 2 | real time |

Full tables, settings and caveats: Backlog tasks [T-12](backlog/tasks/), [T-17](backlog/tasks/) and
[T-21](backlog/tasks/) implementation notes.

### Limitations

- All people share one plane, so people at very different depths do not get parallax relative to each other.
- Only people that M3 segments are protected; two partly hidden faces in one group photo are still missed.
- Large camera moves reveal inpainting artifacts, so motion is kept small (≤ 3 % translation).
- Exp 2 aging is synthetic and on indoor photos.

## Demo videos

<!-- TODO(Lefia): drag the mp4 files into this README on github.com (Edit → drop file), or attach them to a release. -->
Demo videos: _to be added_. The [live 3D album](https://lefia.github.io/walk-into-old-photos/) shows the
same result interactively.

## Repository layout

```
run.py                 CLI: chains M1..M6
configs/default.yaml   shared config (schema in docs/interfaces.md)
src/m1_prepare.py … src/m6_camera.py   one file per module
src/album.py, src/album3d.py           printable album and interactive 3D album
src/common/            image/array I/O, mask helpers, config loading
eval/                  Exp 1 (SVD baseline, face metrics), Exp 2 (depth on aged photos)
tests/                 pytest, runs on samples/golden
samples/<id>/          public input photos + source.json (+ motion_mask.png, album.json)
docs/                  spec, interfaces (file contract), decisions log, background
backlog/               task board (Backlog.md); implementation notes hold the raw results
```

How we worked: tasks on a [Backlog.md](https://github.com/MrLesk/Backlog.md) board, one branch and pull
request per task, a fixed file contract between modules, and AI coding agents guided by
[`AGENTS.md`](AGENTS.md) (see the AI use note below).

## Team

| Member | Main contributions |
| --- | --- |
| Lefia ([@lefia](https://github.com/lefia)) | Project lead and integration; sample photos and motion masks; tests; Exp 1 and Exp 2; SVD baseline; 3D album; licence checks |
| [@MarginalpersonQQ](https://github.com/MarginalpersonQQ) | M1 Prepare, M2 Depth, M6 Virtual camera, batch run on all photos |
| [@Chiwa42](https://github.com/Chiwa42) | M3 Segment, M4 Inpaint, M5 Motion, reminiscence album |
| Petlu Linu Zenas Paul | Course report and slides |
| Lonappan Dhandapani Logesh | Course report and slides |

## AI use

Generative AI in the product: LaMa fills background holes; the dynamic mode's motion is procedural (no
generative model). Stable Video Diffusion and insightface are used only in `eval/` as an experimental
baseline and metric, on public-domain photos. Parts of the code and documentation were written with AI
coding assistants (Claude Code, Gemini/Antigravity) and reviewed by team members through pull requests.

## Licence

Our code is released under the [GNU AGPL-3.0](LICENSE), because M3 depends on Ultralytics YOLOv8
(AGPL-3.0). Sample photos are public domain; bundled fonts are under the SIL OFL 1.1. Model weights are
**not** included and keep their own licences; some (SVD, insightface `buffalo_l`) are for non-commercial
research only. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Acknowledgements

Photos: Wikimedia Commons (works by Lee Huo-tseng 李火增, Peng Ruilin 彭瑞麟 and others; individual
credits in each `samples/<id>/source.json`). Models: Apple Depth Pro, Depth Anything V2, Ultralytics
YOLOv8, Meta SAM 2, LaMa (Samsung AI), Stability AI Stable Video Diffusion, InsightFace. Dataset:
NYU Depth V2 (Silberman et al., ECCV 2012).
