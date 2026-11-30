"""Image, array and meta.json I/O. Every module reads and writes through these functions.

Colour images are RGB uint8 (H, W, 3). Bare cv2.imread/imwrite use BGR, so do not call them directly.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np


def _to_uint8(img: np.ndarray) -> np.ndarray:
    if img.dtype == np.uint8:
        return img
    if img.dtype == np.uint16:
        return (img / 257.0).round().astype(np.uint8)
    if np.issubdtype(img.dtype, np.floating):
        return (np.clip(img, 0.0, 1.0) * 255.0).round().astype(np.uint8)
    raise ValueError(f"unsupported image dtype {img.dtype}")


def load_rgb(path: Path) -> np.ndarray:
    """Load any image (gray, RGB, RGBA, 8 or 16 bit) as RGB uint8 (H, W, 3).

    Transparent pixels are composited onto white.
    """
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(f"cannot read image: {path}")
    img = _to_uint8(img)
    if img.ndim == 2:
        return np.ascontiguousarray(np.repeat(img[:, :, None], 3, axis=2))
    if img.shape[2] == 4:
        bgr = img[:, :, :3].astype(np.float32)
        a = img[:, :, 3:4].astype(np.float32) / 255.0
        img = (bgr * a + 255.0 * (1.0 - a)).round().astype(np.uint8)
    return np.ascontiguousarray(img[:, :, :3][:, :, ::-1])


def save_rgb(path: Path, img: np.ndarray) -> None:
    if img.dtype != np.uint8 or img.ndim != 3 or img.shape[2] != 3:
        raise ValueError(f"save_rgb expects uint8 (H, W, 3), got {img.dtype} {img.shape}")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), np.ascontiguousarray(img[:, :, ::-1])):
        raise OSError(f"cannot write image: {path}")


def load_gray(path: Path) -> np.ndarray:
    """Load a mask / alpha as uint8 (H, W). Colour inputs are converted to luminance."""
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(f"cannot read image: {path}")
    img = _to_uint8(img)
    if img.ndim == 3:
        code = cv2.COLOR_BGRA2GRAY if img.shape[2] == 4 else cv2.COLOR_BGR2GRAY
        img = cv2.cvtColor(img, code)
    return img


def save_gray(path: Path, img: np.ndarray) -> None:
    if img.dtype != np.uint8 or img.ndim != 2:
        raise ValueError(f"save_gray expects uint8 (H, W), got {img.dtype} {img.shape}")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), img):
        raise OSError(f"cannot write image: {path}")


def load_npy(path: Path) -> np.ndarray:
    return np.load(path).astype(np.float32, copy=False)


def save_npy(path: Path, arr: np.ndarray) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    np.save(path, np.asarray(arr, dtype=np.float32))


def append_meta(photo_dir: Path, module: str, model: str, version: str,
                seed: int | None, seconds: float) -> None:
    """Append one run entry to photo_dir/meta.json (creates the file if missing)."""
    path = Path(photo_dir) / "meta.json"
    meta = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"runs": []}
    meta.setdefault("runs", []).append({
        "module": module,
        "model": model,
        "version": version,
        "seed": seed,
        "seconds": round(float(seconds), 3),
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
