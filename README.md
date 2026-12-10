# Walk Into Old Photos

Turn an old photo into a short video where the camera moves through the scene and the background can
come alive, without ever changing the person's face. Uses public-domain photos and public datasets.
Computer Vision final project, Group 3 · USR competition entry.

- Pick something to do: `backlog browser` (web board) or `backlog task list` — tasks live in [`backlog/tasks/`](backlog/tasks/).
  Install once: `npm i -g backlog.md` (or see https://github.com/MrLesk/Backlog.md)
- What we build and acceptance criteria: [`docs/spec.md`](docs/spec.md)
- File contract and config: [`docs/interfaces.md`](docs/interfaces.md)
- Why things are the way they are: [`docs/decisions.md`](docs/decisions.md)
- Background (course, competition): [`docs/context/project-background.md`](docs/context/project-background.md)
- Using an AI agent? It reads [`AGENTS.md`](AGENTS.md) (Claude Code via `CLAUDE.md`).

## Architecture

```mermaid
flowchart LR
    subgraph IN["samples/ID/ (committed, public photos only)"]
        O[original.png]
        S[source.json<br/>PD / CC0 / CC BY]
        MM[motion_mask.png<br/>dynamic only]
        AJ[album.json<br/>optional]
    end

    RUN{{run.py<br/>checks source.json,<br/>copies to photos/ID/}}
    O --> RUN
    S --> RUN

    subgraph PIPE["photos/ID/ (gitignored)"]
        M1[M1 Prepare<br/>resize, crop to /8] -->|restored.png| M2[M2 Depth<br/>Depth Pro]
        M1 -->|restored.png| M3[M3 Segment<br/>YOLOv8-seg + SAM 2]
        M2 -->|depth.npy, K.json| M4[M4 Inpaint<br/>LaMa + cv2.inpaint]
        M3 -->|person_alpha.png| M4
        M4 -->|bg_rgb.png, bg_depth.npy| M5[M5 Motion<br/>procedural<br/>dynamic only]
        M4 -->|bg_rgb.png, bg_depth.npy| M6
        M5 -->|bg_frames/| M6[M6 Virtual camera<br/>NumPy K R t + numba z-buffer]
        M3 -->|person_alpha.png| M6
        M1 -->|restored.png = person layer| M6
    end
    RUN --> M1
    MM -. only when M5 runs .-> M5

    M6 -->|out_25d.mp4 / out_dynamic.mp4| ALL[run.py --all<br/>outputs/videos/]
    ALL --> ALB[src/album.py<br/>outputs/album/index.html + data.js]
    M4 -. bg_rgb, bg_depth .-> ALB3D[src/album3d.py<br/>outputs/album-3d/index.html<br/>real-time WebGL 2]
    M3 -. person_alpha .-> ALB3D
    M1 -. restored.png .-> ALB3D
    S --> ALB
    AJ --> ALB
    S --> ALB3D
    AJ --> ALB3D
    ALL --> EVAL[eval/<br/>Exp 1 faces + SVD baseline, Exp 2 NYU aging]
```

- **The person never enters a generative model in the pipeline.** M6 (and the real-time WebGL 2 viewer
  in `src/album3d.py`) warps the person layer (`restored.png` inside `person_alpha`) with a plane
  homography `H = K_out (R + t nᵀ / d) K⁻¹`; only the background goes through LaMa (and `eval/`
  separately runs SVD on whole public photos as the Exp 1(a) comparison baseline).
- GPU (lab server): M2, M3, M4, and `eval/` (Exp 1(a) SVD baseline, Exp 1/2 evaluation). CPU: M1, M5 procedural, M6, album/album3d.
- File names, dtypes and units for every arrow: [`docs/interfaces.md`](docs/interfaces.md).

## Working on a task (Backlog.md)

Tasks are Markdown files in `backlog/tasks/`, but edit them only through the `backlog` CLI
(needs Node.js: `npm i -g backlog.md`). A task is short on purpose: the description says *what*
and points to the spec section that says *how*; the acceptance criteria (AC) are the checklist for
"done"; comments hold how-to-start hints; implementation notes are the handoff for the next person.

```bash
backlog task list --plain                       # what exists, status, assignee
backlog task view T-04 --plain                  # one task: description, AC, notes, dependencies
backlog task edit T-04 -s "In Progress" -a @yourname   # claim it before you start
backlog task edit T-04 --check-ac 1             # tick an acceptance criterion
backlog task edit T-04 --append-notes "what I did, what is missing, GPU + runtime"
backlog task edit T-04 -s Done                  # all AC ticked and uv run pytest passes
backlog browser                                 # same board in a web page
```

Pick a task whose dependencies are Done, read the spec section it links, work on a branch, open a PR.

## Quick start

Needs [uv](https://docs.astral.sh/uv/). M1–M6 (`m5.method: procedural`), `src/album.py` and `src/album3d.py` are implemented; 11 public samples are in `samples/`. SVD is used
only in `eval/` for the Exp 1(a) baseline (`T-17`).

Model weights are not in git. Download Depth Pro (1.9 GB) once by hand, or set `m2.model: depth_anything_v2`
(M2 stops with an error if it is missing); LaMa, YOLOv8-seg, SAM 2 and Depth Anything V2 download
themselves on first use:

```bash
mkdir -p checkpoints
curl -L -o checkpoints/depth_pro.pt https://ml-site.cdn-apple.com/models/depth-pro/depth_pro.pt
```

Dynamic mode burns in an AI label. Set `m6.label_font` to a Traditional Chinese font file (for example
`/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc` on Linux, `C:/Windows/Fonts/msjh.ttc` on
Windows) in a per-photo `samples/<id>/config.yaml` or your local config; when it is empty the label
falls back to English.

```bash
uv sync                                   # creates .venv from uv.lock
uv run python run.py --photo golden --mode 25d
uv run python -m src.album3d               # interactive album -> outputs/album-3d/index.html
uv run pytest -q
```

GPU work runs on the lab GPU server (`uv sync`, then `CUDA_VISIBLE_DEVICES=<id> uv run ...`).
Colab fallback: `!pip install -q uv` then `!uv pip install --system -e .` (keeps Colab's CUDA torch).
