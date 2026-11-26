# AGENTS.md

Instructions for AI coding agents (Claude Code, Codex, Antigravity, Cursor, Copilot) in this repo.
Humans: read `README.md` first.

## What this project is

"Walk Into Old Photos" turns a public old photo into a ~3 s video: a virtual camera moves through the
scene (2.5D), and optionally the background moves. **The person is never sent to a generative model**,
so faces stay exactly as in the original. Computer Vision course final project + USR competition entry.

Read before working:

1. `TASKS.md` — pick a task, read its "Done when" and Handoff notes
2. `docs/spec.md` — what to build (your module's section)
3. `docs/interfaces.md` — file contract and config keys (the most important file)
4. `docs/decisions.md` — why things are the way they are

## Rules (do not break, do not "improve" away)

1. **Person pixels never enter a generative model in the pipeline.** The person layer is taken from
   `restored.png` and warped by a plane homography only. The single exception is the Exp 1(a)
   evaluation baseline in `eval/`, which runs SVD on whole public photos to show what goes wrong.
2. **Follow `docs/interfaces.md` exactly.** To change file names, dtypes, units, or config keys,
   propose it in `TASKS.md` → "Interface change proposals" and wait for Lefia's approval. Do not
   reverse a `docs/decisions.md` entry without asking.
3. **Public data only.** Photos must have a `source.json` with an allowed license. Do not add private
   or family photos. Never commit `photos/`, `outputs/`, model weights, or videos.
4. **Work by task.** Claim a task in `TASKS.md` before starting; touch only the files that task needs.
   Shared files (`run.py`, `src/common/`, `configs/default.yaml`) belong to T1/integration: ask before
   changing them. Pin exact versions in `requirements.txt`.
5. **Label AI content.** Dynamic-mode videos carry the burned-in label (M6). Do not remove it.
6. **Leave a trail.** When you stop, update the task's status and add a Handoff note: what is done,
   what is missing, what you tried. If you made a choice someone could undo by accident, add it to
   `docs/decisions.md`.

## Commands

```bash
pip install -r requirements.txt            # Python 3.10
python run.py --photo golden --mode 25d    # copies samples/golden/ → photos/golden/, runs there
python run.py --photo golden --mode dynamic
python run.py --photo golden --only m4     # one module
python run.py --all --mode 25d             # every samples/<id>/, videos → outputs/videos/
pytest -q                                  # must pass before you mark a task done
```

(`run.py`, `src/`, and `requirements.txt` are created by T1. If missing, start with T1.)

## Layout

```
run.py                 # CLI: chains M1..M6
configs/default.yaml   # shared config, schema in docs/interfaces.md
src/m1_prepare.py  src/m2_depth.py  src/m3_segment.py
src/m4_inpaint.py  src/m5_motion.py src/m6_camera.py   # M6 = core CV part
src/common/            # io.py, masks.py
eval/                  # Exp 1, Exp 2
tests/                 # run on photos/golden/
samples/<id>/          # public inputs (committed): original.png, source.json, [motion_mask.png]
photos/<id>/           # working files (gitignored)
outputs/               # videos and demo page (gitignored)
docs/                  # spec, interfaces, decisions, reviews, context
```

## How to work

- Always get the golden sample working first, then other photos.
- `run(photo_dir: Path, cfg: dict) -> None`; read and write only your module's files.
- Images and arrays only through `src/common/io.py`.
- M6 is graded as the course's CV content: write K[R|t], back-projection, and the plane homography in
  plain NumPy/OpenCV. `numba` is allowed only for the z-buffer raster loop.
- GPU = Colab (Lefia has ~200 compute units; L4 for most work, A100 only for SVD batches). GPU modules end `run()` with `del model; gc.collect(); torch.cuda.empty_cache()`.
  Report runtime in your Handoff note.
- Reviews from other agents go to `docs/reviews/YYYY-MM-DD-<agent>-<topic>.md`. Do not apply a
  review's suggestions without the human's go-ahead.

## Language

Code, comments, and repo docs in English (two teammates do not read Chinese).
The USR competition write-up is in Traditional Chinese (Taiwan).
Chat with each teammate in the language they write to you in.
