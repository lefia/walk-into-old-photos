---
id: T-01
title: 'Repo skeleton: run.py, src/common, config, requirements'
status: To Do
assignee: []
created_date: '2026-11-27T06:30:16Z'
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
Create run.py (CLI chaining M1..M6, --photo/--all/--mode/--only), src/common/io.py and masks.py, configs/default.yaml, requirements.txt (pinned), pytest setup. See docs/interfaces.md for signatures and config schema.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 python run.py --photo golden --only m1 runs (M1 may be a stub)
- [ ] #2 run.py copies samples/<id>/ into photos/<id>/ and refuses a missing or invalid source.json
- [ ] #3 pytest runs
<!-- AC:END -->
