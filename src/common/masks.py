"""Shared mask helpers (see docs/interfaces.md). M4, M5 and tests all use dilate_person_mask."""
from __future__ import annotations

import cv2
import numpy as np


def dilate_person_mask(person_alpha: np.ndarray, radius_px: int) -> np.ndarray:
    """(person_alpha >= 128) dilated with an elliptical kernel of radius radius_px. Returns bool (H, W)."""
    if person_alpha.ndim != 2:
        raise ValueError(f"person_alpha must be (H, W), got shape {person_alpha.shape}")
    mask = (person_alpha >= 128).astype(np.uint8)
    if radius_px <= 0:
        return mask.astype(bool)
    size = 2 * int(radius_px) + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    return cv2.dilate(mask, kernel).astype(bool)
