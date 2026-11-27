---
id: T-01
title: 'Repo skeleton: run.py, src/common, config, uv project'
status: To Do
assignee: []
created_date: '2026-11-27T06:30:16Z'
updated_date: '2026-11-27T06:48:29Z'
labels:
  - integration
milestone: m-0
dependencies: []
references:
  - docs/interfaces.md
priority: high
ordinal: 1000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Create run.py (CLI chaining M1..M6, --photo/--all/--mode/--only), src/common/io.py and masks.py, configs/default.yaml, a uv project (pyproject.toml with requires-python >=3.10, uv.lock committed; torch as a lower bound, not an exact pin, so Colab can keep its CUDA torch), pytest as a dev dependency (uv add --dev pytest). See docs/interfaces.md for signatures and config schema.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 run.py copies samples/<id>/ into photos/<id>/ and refuses a missing or invalid source.json
- [ ] #2 uv run python run.py --photo golden --only m1 runs (M1 may be a stub)
- [ ] #3 uv run pytest runs
- [ ] #4 uv sync works from a fresh clone; uv pip install --system -e . works in Colab
<!-- AC:END -->
