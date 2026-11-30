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
