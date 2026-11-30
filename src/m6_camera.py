"""M6 Virtual camera + compositing: -> out_<mode>.mp4, camera.json, poses.npy (docs/spec.md section 5). Not implemented yet: task T-07."""
from __future__ import annotations

from pathlib import Path

import numpy as np


def run(photo_dir: Path, cfg: dict) -> None:
    raise NotImplementedError("m6_camera is not implemented yet (backlog task T-07)")


def render_frames(photo_dir: Path, cfg: dict) -> np.ndarray:
    """uint8 (N, H, W, 3) RGB pre-encode frames, without the label. Used by tests."""
    raise NotImplementedError("m6_camera.render_frames is not implemented yet (backlog task T-07)")
