---
id: T-03
title: M1 Prepare
status: Done
assignee:
  - '@MarginalpersonQQ'
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-30T15:21:49Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-01
references:
  - docs/spec.md
priority: high
ordinal: 3000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Resize to long side <= 1536, RGB uint8, crop so H and W are multiples of 8. See docs/spec.md M1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 photos/golden/restored.png meets docs/interfaces.md
- [x] #2 Contract tests for restored.png pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-30 (@MarginalpersonQQ): Checked src/m1_prepare.py against docs/spec.md M1, no code change needed. Golden: original 2570x1673 -> restored.png 1536x1000 RGB uint8 (gray content, 3 identical channels), 0.1 s on CPU, meta.json entry written. Added tests/test_m1.py::test_golden_restored_contract (dtype/shape/long side/multiples of 8/crop <= 7 px; skips if photos/golden/restored.png is missing). uv run pytest -q: 58 passed. Denoise decision: keep m1.denoise false. Golden is a clean scan with little grain, and NLM denoise would also soften faces in the person layer. Revisit per photo in T-09 via samples/<id>/config.yaml if a scan is very noisy. ESRGAN stays P2.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T07:38:12Z

---

2026-11-30 (T-01): src/m1_prepare.py already does resize to m1.max_long_side, RGB uint8, crop to multiples of 8, optional denoise, append_meta. Remaining for T-03: check on golden once T-02 adds it, decide denoise strength, ESRGAN stays P2.

---

created: 2026-11-30T09:39:02Z

---

2026-11-30: update to the note above: golden is already in (PR #3); M1 runs on it (restored.png 1536x1000). Remaining: check restored.png against docs/interfaces.md, decide denoise strength.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
M1 checked against docs/spec.md M1; no code change needed. Added a golden contract test for restored.png (tests/test_m1.py). Golden: 2570x1673 -> 1536x1000 RGB uint8. uv run pytest -q: 58 passed. m1.denoise stays false (clean scan; denoise would soften faces in the person layer).
<!-- SECTION:FINAL_SUMMARY:END -->
