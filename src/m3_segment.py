"""M3 Segment: restored.png -> person_alpha.png (docs/spec.md section 5)."""
from __future__ import annotations

import gc
import logging
import time
from pathlib import Path

import cv2
import numpy as np

from src.common.io import append_meta, load_rgb, save_gray

CHECKPOINTS = Path(__file__).resolve().parents[1] / "checkpoints"
YOLO_WEIGHTS = "yolov8x-seg.pt"
SAM_WEIGHTS = "sam2_b.pt"
LOGGER = logging.getLogger(__name__)


def _release_gpu() -> None:
    import torch

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def _detect_people(bgr: np.ndarray, confidence: float) -> tuple[np.ndarray, list[list[float]]]:
    from ultralytics import YOLO

    CHECKPOINTS.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(CHECKPOINTS / YOLO_WEIGHTS))
    try:
        result = model.predict(bgr, classes=[0], conf=confidence, retina_masks=True, verbose=False)[0].cpu()
        if result.masks is None:
            return np.zeros(bgr.shape[:2], dtype=bool), []
        # Retina masks are already in the coordinates of restored.png.
        people = (result.boxes.cls == 0) & (result.boxes.conf >= confidence)
        masks = result.masks.data[people].numpy()
        return np.any(masks, axis=0), result.boxes.xyxy[people].tolist()
    finally:
        del model
        _release_gpu()


def _refine_people(bgr: np.ndarray, boxes: list[list[float]]) -> np.ndarray:
    from ultralytics import SAM

    model = SAM(str(CHECKPOINTS / SAM_WEIGHTS))
    try:
        result = model.predict(bgr, bboxes=boxes, verbose=False)[0].cpu()
        if result.masks is None:
            raise RuntimeError("SAM 2 returned no person masks")
        masks = result.masks.data.numpy()
        if masks.shape != (len(boxes), *bgr.shape[:2]) or not masks.any(axis=(1, 2)).all():
            raise RuntimeError("SAM 2 did not return a usable mask for each person box")
        return np.any(masks, axis=0)
    finally:
        del model
        _release_gpu()


def feather_alpha(mask: np.ndarray, radius: int) -> np.ndarray:
    """Soften the silhouette outside the detected person while keeping its pixels opaque."""
    alpha = mask.astype(np.uint8) * 255
    if radius > 0:
        size = 2 * radius + 1
        alpha = cv2.GaussianBlur(alpha, (size, size), 0)
        alpha[mask] = 255
    return alpha


def run(photo_dir: Path, cfg: dict) -> None:
    import ultralytics

    t0 = time.perf_counter()
    c = cfg["m3"]
    bgr = cv2.cvtColor(load_rgb(photo_dir / "restored.png"), cv2.COLOR_RGB2BGR)
    mask, boxes = _detect_people(bgr, c["yolo_conf"])
    model = YOLO_WEIGHTS
    if boxes and c["refine"] == "sam2":
        try:
            mask = _refine_people(bgr, boxes)
        except Exception as exc:
            LOGGER.warning("SAM 2 refinement failed; using YOLO person masks: %s", exc)
        else:
            model += "+" + SAM_WEIGHTS
    save_gray(photo_dir / "person_alpha.png", feather_alpha(mask, c["feather_px"]))
    append_meta(photo_dir, "m3", model, ultralytics.__version__, None, time.perf_counter() - t0)
