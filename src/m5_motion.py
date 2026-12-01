"""M5 Background motion: render a loop of background textures for dynamic mode."""
from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from src.common.io import append_meta, load_gray, load_rgb, save_gray, save_rgb
from src.common.masks import dilate_person_mask


def procedural_frames(
    background: np.ndarray,
    motion_mask: np.ndarray,
    frames: int,
    flow: np.ndarray,
    feather: float,
) -> Iterator[np.ndarray]:
    """Blend two shifted textures, keeping all pixels outside motion_mask unchanged."""
    if not motion_mask.any() or not flow.any():
        for _ in range(frames):
            yield background
        return

    height, width = motion_mask.shape
    if feather > 0:
        distance = cv2.distanceTransform(motion_mask.astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        opacity = np.clip(distance[motion_mask, None] / feather, 0, 1)
    else:
        opacity = 1.0
    original = background[motion_mask].astype(np.float32)
    source = background.astype(np.float32)
    x, y = np.meshgrid(np.arange(width, dtype=np.float32), np.arange(height, dtype=np.float32))
    dx, dy = flow

    def sample(phase: float) -> np.ndarray:
        shifted = cv2.remap(source, x - phase * dx, y - phase * dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        return shifted[motion_mask]

    for index in range(frames):
        phase = index / frames
        second_phase = (phase + 0.5) % 1.0
        # Each texture's weight reaches zero as that texture wraps to phase zero.
        first_weight = 1.0 - abs(2.0 * phase - 1.0)
        moved = first_weight * sample(phase) + (1.0 - first_weight) * sample(second_phase)
        frame = background.copy()
        frame[motion_mask] = np.rint(original + opacity * (moved - original)).astype(np.uint8)
        yield frame


def run(photo_dir: Path, cfg: dict) -> None:
    start = time.perf_counter()
    settings = cfg["m5"]
    method = settings["method"]
    if method == "svd":
        raise NotImplementedError("m5.method=svd is tracked in Backlog task T-17")
    if method != "procedural":
        raise ValueError(f"Unknown m5.method {method!r}")

    count = cfg["frames"]
    if type(count) is not int or count < 1:
        raise ValueError("frames must be a positive integer")
    flow = np.asarray(settings["flow_px"], dtype=np.float32)
    if flow.shape != (2,) or not np.isfinite(flow).all():
        raise ValueError("m5.flow_px must contain two finite numbers [dx, dy]")
    feather = float(settings["feather_px"])
    if not np.isfinite(feather) or feather < 0:
        raise ValueError("m5.feather_px must be finite and non-negative")

    background = load_rgb(photo_dir / "bg_rgb.png")
    alpha = load_gray(photo_dir / "person_alpha.png")
    if alpha.shape != background.shape[:2]:
        raise ValueError("person_alpha.png must match bg_rgb.png dimensions")
    mask_path = photo_dir / "motion_mask.png"
    height, width = alpha.shape
    drawn = cv2.resize(load_gray(mask_path), (width, height), interpolation=cv2.INTER_NEAREST)
    motion_mask = (drawn >= 128) & ~dilate_person_mask(alpha, cfg["m4"]["dilate_px"])

    frames_dir = photo_dir / "bg_frames"
    # Finish generating the new frame set before replacing any previous outputs.
    with TemporaryDirectory(dir=photo_dir, prefix=".m5-") as temp:
        staged = Path(temp)
        for index, frame in enumerate(procedural_frames(background, motion_mask, count, flow, feather)):
            save_rgb(staged / f"{index:04d}.png", frame)
        save_gray(staged / mask_path.name, motion_mask.astype(np.uint8) * 255)
        frames_dir.mkdir(exist_ok=True)
        for index in range(count):
            name = f"{index:04d}.png"
            (staged / name).replace(frames_dir / name)
        for path in frames_dir.glob("*.png"):
            stem = path.stem
            if path.is_file() and stem.isascii() and stem.isdigit():
                index = int(stem)
                if index >= count and path.name == f"{index:04d}.png":
                    path.unlink()
        (staged / mask_path.name).replace(mask_path)
    append_meta(photo_dir, "m5", "procedural", cv2.__version__, None, time.perf_counter() - start)
