---
id: T-07
title: M6 Camera + compositing (25d)
status: To Do
assignee: []
created_date: '2026-11-27T06:30:38Z'
updated_date: '2026-11-30T09:23:20Z'
labels:
  - module
milestone: m-0
dependencies:
  - T-06
references:
  - docs/spec.md
priority: high
ordinal: 7000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Core CV part: K_out, camera paths, background mesh with z-buffer, person plane homography H_i, composite, encode. See docs/spec.md M6.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 photos/golden/out_25d.mp4 is produced by one command
- [ ] #2 Acceptance criteria 1 and 3 in docs/spec.md section 7 pass
- [ ] #3 K[R|t], back-projection and homography are plain NumPy/OpenCV
<!-- AC:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T07:24:59Z

---

2026-11-30: 12/04 entry uses dolly_in and pan_lr only; orbit_small optional after submission.

---

created: 2026-11-30T08:45:03Z

---

How to start: M6 is CPU (NumPy + numba), no GPU needed. Encode with imageio_ffmpeg.write_frames(path, (W, H), fps=cfg['fps'], codec='libx264', pix_fmt_out='yuv420p', output_params=['-crf', str(cfg['m6']['crf'])]); call .send(None) first, then .send(frame.tobytes()) per RGB uint8 frame, then .close(). Label font: download Noto Sans TC (OFL) into weights/fonts/ (gitignored) and set m6.label_font in your local config; empty falls back to the English label. Build render_frames() first and test acceptance criterion 3 on it before encoding.

---

created: 2026-11-30T08:58:53Z

---

Needs samples/golden/ from T-02 before you can run or test this module.

---

created: 2026-11-30T09:23:20Z

---

2026-11-30: samples/golden/ is on main once PR #3 merges; the 'needs golden' note above no longer applies.

---
<!-- COMMENTS:END -->
