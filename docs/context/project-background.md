# Project background

Context for humans and agents (as of 2026-11-27).

## Course

- Computer Vision (taught in English), 2026–27 first semester (ROC 115-1).
- Final project, Group 3, 5 members: 方廷原, 邱晏鈞, Lefia, Petlu Linu Zenas Paul,
  Lonappan Dhandapani Logesh. Work is organized by task (Backlog.md, `backlog/tasks/`), not by person.
- Proposal presented 2026-11-11. Since then the scope was simplified (see `docs/decisions.md`,
  2026-11-27): no user study, no private photos, public resources only.

## Competition (USR 共創長者幸福人生成果競賽, ROC 115-1)

- Organizer: 台灣法律資訊中心 (elder human-rights clinic program). Theme: improving elders' quality of life.
- Planned category: 學習成果展示組 (learning-outcome showcase; code can be submitted).
- Entry in Chinese; any AI use must be stated.
- Required sections: 問題緣起, 創作理念, 因應策略, 實施方式, 預期成果.
- Dates: registration + submission 2026-12-04; preliminary results 2026-12-11; final 2026-12-19.
- IP of entries transfers to the organizer: use only public-domain / openly licensed photos and
  credit them from `source.json`.

## Story for the write-up

Old photos are how elders share memories with family, but they are flat, faded, and rarely looked at
together. Generative video tools can animate a photo, but they often change faces and invent details,
which is a problem for memory and raises deepfake and portrait-rights concerns. Our tool makes the
photo move (camera parallax, optional moving trees/water) while guaranteeing the person is untouched,
and labels any AI-generated part. We show this with measurements (Exp 1) and test how photo aging
affects depth estimation (Exp 2).

Elder-rights angles for the write-up: truthfulness (faces never generated), transparency (AI label),
portrait rights and digital legacy as discussion points.

## Links

- Proposal (Chinese, original scope): https://claude.ai/artifact/G3rwGhPuHYLqGqg1cqjT6t
- Implementation plan (Chinese, original scope): https://claude.ai/artifact/YYK1VS6F4Tgzje2gg9GEX3
- Proposal slides (English): https://claude.ai/artifact/HMWuw1JcZDCVZbxDcJjYhm

## Candidate tools (check versions and licenses before installing)

Depth Pro, Depth Anything V2, YOLOv8-seg (ultralytics), simple-lama-inpainting, numba, imageio-ffmpeg,
Pillow, insightface (ArcFace), RAFT (torchvision), Stable Video Diffusion img2vid-xt (diffusers),
SAM 2 (via ultralytics), Real-ESRGAN (P2), NYU Depth V2.
