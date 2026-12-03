---
id: T-16
title: SVD license check vs competition IP clause
status: Done
assignee:
  - '@Lefia'
created_date: '2026-11-27T06:30:40Z'
updated_date: '2026-12-03T04:29:03Z'
labels:
  - admin
milestone: m-1
dependencies: []
priority: high
ordinal: 16000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Check the Stability AI Community License for Stable Video Diffusion against the USR rule that transfers IP of entries to the organizer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 One paragraph in the notes: allowed or not, with links
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 (Claude for @Lefia), from the official rules PDF (115-1 USR 共創長者幸福人生成果競賽辦法) and the model licences. Not legal advice.

What the competition asks: rule 玖.二 says the economic rights of every entry transfer to the organiser for free; the signed 附件(一) instead grants Nat'l Chung Cheng Univ. a non-exclusive, free, sublicensable licence (it may use CC BY-NC-SA 4.0). 附件(一) 一/二 also make us warrant that nothing in the entry infringes a third party and that adapted work has the original owner's permission. 玖.一 requires naming every AI tool, what it did and how much.

Videos, album, write-up (the 12/04 entry): allowed. Photos are PD / CC BY with credits (T-18). Model outputs are not restricted by the licences we use: Depth Pro code + depth_pro.pt use Apple's permissive sample-code LICENSE (README: "The model weights are released under the LICENSE terms"; the research-only apple-amlr licence is for DepthPro2, which we do not use); Depth Anything V2 Small, LaMa big-lama and SAM 2 are Apache-2.0; YOLOv8 (ultralytics) is AGPL-3.0, which covers the code and weights, not the masks it outputs.

Source code: risky. src/m3_segment.py imports ultralytics (AGPL-3.0). If our code is part of the entry, the organiser's right to relicense it (CC BY-NC-SA or anything else) conflicts with AGPL copyleft, and we cannot transfer rights in ultralytics, Depth Pro, LaMa or SAM 2 at all. Recommendation for 12/04: do not attach the source code or any weights; describe the method in the write-up and demo it at the final. If code must be shared, state that it stays under AGPL-3.0 with third-party licences listed, or replace M3's ultralytics path (P2).

SVD: not used in the 12/04 entry (M5 is procedural), so the Stability AI Community License check moves to T-17 before SVD is run.

For T-11: the AI-use statement must list Depth Pro / Depth Anything V2 (depth), YOLOv8-seg + SAM 2 (person masks), LaMa (background fill only), the procedural motion (not generative), and the AI assistants used to write code and text (Claude Code, Gemini/Antigravity).

Sources: rules PDF in the team Drive; https://github.com/apple/ml-depth-pro (LICENSE, README); https://huggingface.co/apple/DepthPro2 (apple-amlr, for comparison).
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
created: 2026-11-30T08:45:03Z

---

2026-11-30: also check ultralytics (YOLOv8 / SAM 2 wrapper) is AGPL-3.0 and our code goes to the organiser under the IP-transfer clause. Likely fine if the submitted code is published under AGPL-compatible terms, but confirm before 12/04 or switch M3 to a non-AGPL path (e.g. SAM 2 from facebookresearch, Apache-2.0, with a torchvision Mask R-CNN detector, BSD).

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Checked model and photo licences against the USR rules: videos, album and write-up are fine; attaching our source code is risky because M3 imports AGPL-3.0 ultralytics and the organiser gets relicensing rights. Recommend not attaching code or weights on 12/04. SVD check moves to T-17.
<!-- SECTION:FINAL_SUMMARY:END -->
