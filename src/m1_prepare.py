"""M1 Prepare: original.png -> restored.png (docs/spec.md 5, M1).

Long side <= m1.max_long_side, RGB uint8, then crop at most 7 px from bottom/right so H and W are
multiples of 8. Written in T-01 as the minimal working module; T-03 owns further changes.
"""
from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np

from src.common.io import append_meta, load_rgb, save_rgb


def prepare(img: np.ndarray, max_long_side: int, denoise: bool = False) -> np.ndarray:
    h, w = img.shape[:2]
    scale = min(1.0, max_long_side / max(h, w))
    if scale < 1.0:
        size = (max(8, round(w * scale)), max(8, round(h * scale)))
        img = cv2.resize(img, size, interpolation=cv2.INTER_AREA)
    if denoise:  # OpenCV expects BGR here
        bgr = cv2.fastNlMeansDenoisingColored(np.ascontiguousarray(img[:, :, ::-1]), None, 3, 3, 7, 21)
        img = bgr[:, :, ::-1]
    h, w = img.shape[:2]
    if h < 8 or w < 8:
        raise ValueError(f"image too small after resize: {w}x{h} (needs at least 8x8)")
    return np.ascontiguousarray(img[: h - h % 8, : w - w % 8])


def run(photo_dir: Path, cfg: dict) -> None:
    t0 = time.time()
    c = cfg["m1"]
    if c.get("esrgan"):
        raise NotImplementedError("m1.esrgan is P2 and not implemented yet")
    img = prepare(load_rgb(photo_dir / "original.png"), c["max_long_side"], c.get("denoise", False))
    save_rgb(photo_dir / "restored.png", img)
    append_meta(photo_dir, "m1", "opencv-resize", cv2.__version__, None, time.time() - t0)
