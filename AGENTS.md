# AGENTS.md

Instructions for AI coding agents (Claude Code, Codex, Antigravity, Cursor, Copilot) in this repo.
Humans: read `README.md` first.

## What this project is

"Walk Into Old Photos" turns a public old photo into a ~3 s video: a virtual camera moves through the
scene (2.5D), and optionally the background moves. **The person is never sent to a generative model**,
so faces stay exactly as in the original. Computer Vision course final project + USR competition entry.

Read before working:

1. Backlog — run `backlog task list --plain`, pick a task, `backlog task view <id> --plain`
   (acceptance criteria + notes from whoever worked on it before)
2. `docs/spec.md` — what to build (your module's section)
3. `docs/interfaces.md` — file contract and config keys (the most important file)
4. `docs/decisions.md` — why things are the way they are

## Rules (do not break, do not "improve" away)

1. **Person pixels never enter a generative model in the pipeline.** The person layer is taken from
   `restored.png` and warped by a plane homography only. The single exception is the Exp 1(a)
   evaluation baseline in `eval/`, which runs SVD on whole public photos to show what goes wrong.
2. **Follow `docs/interfaces.md` exactly.** To change file names, dtypes, units, or config keys,
   create a Backlog task labelled `interface-change` assigned to @Lefia and wait for her approval.
   Then update `docs/interfaces.md`, `configs/default.yaml`, tests, and `docs/decisions.md` together.
   Do not reverse a `docs/decisions.md` entry without asking.
3. **Public data only.** Photos must have a `source.json` with an allowed license. Do not add private
   or family photos. Never commit `photos/`, `outputs/`, model weights, or videos.
4. **Work by task.** Pick a To Do task whose dependencies are Done; set it In Progress with your
   name as assignee before starting; touch only the files that task needs. Shared files (`run.py`,
   `src/common/`, `configs/default.yaml`) belong to T-01/integration: ask before changing them. Add packages with `uv add <pkg>` (never edit `uv.lock` by hand); commit `pyproject.toml` and `uv.lock` together.
5. **Label AI content.** Dynamic-mode videos carry the burned-in label (M6). Do not remove it.
6. **Leave a trail.** When you stop, update the task with implementation notes: what is done, what
   is missing, what you tried. If it is not finished, move it back to To Do so anyone can continue. If you made a choice someone could undo by accident, add it to
   `docs/decisions.md`.

## Commands

```bash
uv sync                                    # Python >= 3.10, env from uv.lock (lab GPU server or your PC)
uv run python run.py --photo golden --mode 25d    # copies samples/golden/ → photos/golden/, runs there
uv run python run.py --photo golden --mode dynamic
uv run python run.py --photo golden --only m4     # one module
uv run python run.py --all --mode 25d             # every samples/<id>/, videos → outputs/videos/
uv run pytest -q                                  # must pass before you mark a task done
```

Lab GPU server (default for GPU work): `git clone` the repo, then `uv sync`; pick a free GPU with
`CUDA_VISIBLE_DEVICES=<id> uv run python run.py ...` (check `nvidia-smi` first, the server is shared).
Colab (fallback only): `!pip install -q uv` then `!uv pip install --system -e .` (keeps Colab's CUDA torch).
(`run.py`, `src/`, `pyproject.toml` and `uv.lock` are created by T-01. If missing, start with T-01.)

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
docs/                  # spec, interfaces, decisions, context
backlog/               # tasks and milestones; edit only through the `backlog` CLI
```

## How to work

- Always get the golden sample working first, then other photos.
- `run(photo_dir: Path, cfg: dict) -> None`; read and write only your module's files.
- Images and arrays only through `src/common/io.py`.
- M6 is graded as the course's CV content: write K[R|t], back-projection, and the plane homography in
  plain NumPy/OpenCV. `numba` is allowed only for the z-buffer raster loop.
- GPU = the lab GPU server (team decision 2026-11-30); Colab only as fallback when the server is
  busy or down. Never copy `photos/`, weights or videos into git. GPU modules end `run()` with
  `del model; gc.collect(); torch.cuda.empty_cache()`. Report GPU type and runtime in the task notes.
- Reviews from other agents go to `docs/reviews/YYYY-MM-DD-<agent>-<topic>.md`. Do not apply a
  review's suggestions without the human's go-ahead.

## Language

Code, comments, and repo docs in English (two teammates do not read Chinese).
The USR competition write-up is in Traditional Chinese (Taiwan).
Chat with each teammate in the language they write to you in.

<!-- BACKLOG.MD GUIDELINES START -->
<!-- backlog.md-instructions-version: 1.57.4 -->
<CRITICAL_INSTRUCTION>

## Backlog.md Workflow

This project uses Backlog.md for task and project management.

**At the beginning of each conversation in this project, run `backlog instructions overview` before answering or taking action. Re-read it only if you have not read it yet in the current conversation.**

Use the overview to decide whether to search, read, create, or update Backlog tasks.

Before task lifecycle actions, read the matching detailed guide:
- `backlog instructions task-creation` before creating or splitting tasks
- `backlog instructions task-execution` before planning, changing status or assignee, adding a plan or implementation notes, or implementing task work
- `backlog instructions task-finalization` before checking acceptance criteria, writing final summaries, or moving tasks to terminal statuses

Use `backlog <command> --help` before running unfamiliar commands. Help shows options, fields, and examples.

Do not edit Backlog task, draft, document, decision, or milestone markdown files directly. Use the `backlog` CLI so metadata, relationships, and history stay consistent.

</CRITICAL_INSTRUCTION>
<!-- BACKLOG.MD GUIDELINES END -->
