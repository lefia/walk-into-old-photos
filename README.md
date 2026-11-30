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

Needs [uv](https://docs.astral.sh/uv/). M1 works; M2–M6 raise `NotImplementedError` until their tasks
(T-04 … T-07, T-10) land. `samples/golden/` arrives with T-02.

```bash
uv sync                                   # creates .venv from uv.lock
uv run python run.py --photo golden --mode 25d
uv run pytest -q
```

GPU work runs on the lab GPU server (`uv sync`, then `CUDA_VISIBLE_DEVICES=<id> uv run ...`).
Colab fallback: `!pip install -q uv` then `!uv pip install --system -e .` (keeps Colab's CUDA torch).
