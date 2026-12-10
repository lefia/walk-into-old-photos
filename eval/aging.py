"""Synthetic photo aging for Exp 2. NumPy / OpenCV only, no model, fully deterministic.

age(img, condition, seed, img_idx) uses its own generator, seeded with [seed, img_idx, condition index],
so one picture's result does not depend on which others were processed, or in what order.
"""
from __future__ import annotations

import cv2
import numpy as np

# The order is part of the seed: append new conditions at the end.
CONDITIONS = ("clean", "grayscale", "sepia", "contrast_fade", "grain", "blur", "scratch", "jpeg", "aged_all")

# Classic sepia matrix (RGB rows) divided by its largest row sum, so white stays in range instead of clipping.
SEPIA = np.array([[0.393, 0.769, 0.189], [0.349, 0.686, 0.168], [0.272, 0.534, 0.131]]) / 1.351

# Strength of each condition on its own: clearly damaged, so the effect of one aging type is measurable.
SINGLE = {"contrast": 0.5, "grain": 18.0, "blur": 2.0, "scratches": 12, "dust": 60, "jpeg": 15}
# aged_all: milder steps. All of them at full strength would leave an unreadable picture, not an old photo.
COMBINED = {"contrast": 0.7, "grain": 8.0, "blur": 1.0, "scratches": 5, "dust": 25, "jpeg": 40}
FADE_LIFT = 25.0


def _u8(x: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(x), 0, 255).astype(np.uint8)


def grayscale(img: np.ndarray, rng: np.random.Generator, p: dict = SINGLE) -> np.ndarray:
    return np.repeat(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)[..., None], 3, axis=2)


def sepia(img: np.ndarray, rng: np.random.Generator, p: dict = SINGLE) -> np.ndarray:
    return _u8(img.astype(np.float64) @ SEPIA.T)


def contrast_fade(img: np.ndarray, rng: np.random.Generator, p: dict = SINGLE) -> np.ndarray:
    """Less contrast, blacks lifted."""
    return _u8(128 + FADE_LIFT + p["contrast"] * (img.astype(np.float64) - 128))


def grain(img: np.ndarray, rng: np.random.Generator, p: dict = SINGLE) -> np.ndarray:
    """Luminance noise, slightly clumped like film grain."""
    noise = cv2.GaussianBlur(rng.standard_normal(img.shape[:2]), (0, 0), 0.7)
    return _u8(img + (p["grain"] * noise / max(float(noise.std()), 1e-9))[..., None])


def blur(img: np.ndarray, rng: np.random.Generator, p: dict = SINGLE) -> np.ndarray:
    return cv2.GaussianBlur(img, (0, 0), p["blur"])


def scratch(img: np.ndarray, rng: np.random.Generator, p: dict = SINGLE) -> np.ndarray:
    """Near-vertical bright or dark scratches and dust spots."""
    h, w = img.shape[:2]
    out = np.ascontiguousarray(img).copy()
    for _ in range(p["scratches"]):
        shade = int(rng.choice([25, 235]))
        ys = np.linspace(rng.uniform(-0.2, 0.5) * h, rng.uniform(0.5, 1.2) * h, 12)
        xs = rng.uniform(0, w) + np.cumsum(rng.normal(0, w / 250, len(ys)))
        line = np.stack([xs, ys], axis=1).round().astype(np.int32)
        cv2.polylines(out, [line], False, (shade,) * 3, int(rng.integers(1, 3)), cv2.LINE_AA)
    for _ in range(p["dust"]):
        shade = int(rng.choice([25, 235]))
        at = (int(rng.integers(0, w)), int(rng.integers(0, h)))
        cv2.circle(out, at, int(rng.integers(1, 4)), (shade,) * 3, -1, cv2.LINE_AA)
    return out


def jpeg(img: np.ndarray, rng: np.random.Generator, p: dict = SINGLE) -> np.ndarray:
    ok, buf = cv2.imencode(".jpg", img[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, p["jpeg"]])
    if not ok:
        raise RuntimeError("JPEG encoding failed")
    return np.ascontiguousarray(cv2.imdecode(buf, cv2.IMREAD_COLOR)[:, :, ::-1])


def aged_all(img: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Everything, in the order it happens to a print: tone, fading, soft focus, grain, damage, scan."""
    for step in (sepia, contrast_fade, blur, grain, scratch, jpeg):  # sepia already removes the colour
        img = step(img, rng, COMBINED)
    return img


_TRANSFORMS = {"clean": lambda img, rng: img.copy(), "grayscale": grayscale, "sepia": sepia,
               "contrast_fade": contrast_fade, "grain": grain, "blur": blur, "scratch": scratch, "jpeg": jpeg,
               "aged_all": aged_all}


def age(img: np.ndarray, condition: str, seed: int, img_idx: int) -> np.ndarray:
    """RGB uint8 (H, W, 3) in, RGB uint8 (H, W, 3) out. img_idx >= 0, seed >= 0."""
    if img.dtype != np.uint8 or img.ndim != 3 or img.shape[2] != 3:
        raise ValueError(f"age expects uint8 (H, W, 3), got {img.dtype} {img.shape}")
    rng = np.random.default_rng([seed, img_idx, CONDITIONS.index(condition)])
    return _TRANSFORMS[condition](img, rng)
