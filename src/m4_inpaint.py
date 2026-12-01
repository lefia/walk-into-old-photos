"""M4 Inpaint: fill the dilated person region in RGB and depth (docs/spec.md section 5)."""
from __future__ import annotations

import gc
import time
from pathlib import Path

import cv2
import numpy as np

from src.common.io import append_meta, load_gray, load_npy, load_rgb, save_npy, save_rgb
from src.common.masks import dilate_person_mask

LAMA_CHECKPOINT = Path(__file__).resolve().parents[1] / "checkpoints" / "big-lama.pt"
LAMA_URL = "https://github.com/enesmsahin/simple-lama-inpainting/releases/download/v0.1.0/big-lama.pt"


def _inpaint_rgb(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Run the SimpleLama TorchScript checkpoint with M1's multiple-of-eight dimensions."""
    import torch

    if not LAMA_CHECKPOINT.is_file():
        LAMA_CHECKPOINT.parent.mkdir(parents=True, exist_ok=True)
        torch.hub.download_url_to_file(LAMA_URL, str(LAMA_CHECKPOINT))

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = torch.jit.load(str(LAMA_CHECKPOINT), map_location=device).eval()
    # The input image already has the person's pixels removed by the caller.
    try:
        with torch.inference_mode():
            rgb_tensor = torch.from_numpy(image).permute(2, 0, 1).unsqueeze(0).to(device, torch.float32) / 255
            mask_tensor = torch.from_numpy(mask[None, None]).to(device, torch.int64)
            filled = model(rgb_tensor, mask_tensor)[0].permute(1, 2, 0).clamp(0, 1).cpu().numpy()
            del rgb_tensor, mask_tensor
    finally:
        del model
        gc.collect()
        if device.type == "cuda":
            torch.cuda.empty_cache()

    if filled.shape != image.shape or not np.isfinite(filled).all():
        raise RuntimeError("LaMa returned an invalid background image")
    return np.rint(filled * 255).astype(np.uint8)


def inpaint_depth(depth: np.ndarray, mask: np.ndarray, person: np.ndarray) -> np.ndarray:
    """Fill depth from known background, preserving known pixels and foreground depth bounds."""
    filled = depth.copy()
    if not mask.any() or mask.all():
        # A full mask has no known background depth from which to interpolate.
        return filled

    known = depth[~mask].astype(np.float64)
    near = known.min()
    far = known.max()
    if near == far:
        filled[mask] = near
    else:
        # Quantize only the known values so Telea's internal intensity steps are small in meters.
        levels = np.iinfo(np.uint16).max
        encoded = np.zeros(depth.shape, dtype=np.uint16)
        encoded[~mask] = np.rint((known - near) * (levels / (far - near))).astype(np.uint16)
        repaired = cv2.inpaint(encoded, mask.astype(np.uint8), 3, cv2.INPAINT_TELEA)
        filled[mask] = near + repaired[mask].astype(np.float64) * ((far - near) / levels)
    filled[person] = np.maximum(filled[person], depth[person])
    return filled


def run(photo_dir: Path, cfg: dict) -> None:
    t0 = time.perf_counter()
    rgb = load_rgb(photo_dir / "restored.png")
    depth = load_npy(photo_dir / "depth.npy")
    person_alpha = load_gray(photo_dir / "person_alpha.png")
    if depth.shape != rgb.shape[:2] or person_alpha.shape != rgb.shape[:2]:
        raise ValueError("depth.npy and person_alpha.png must match restored.png dimensions")
    if not np.isfinite(depth).all() or (depth <= 0).any():
        raise ValueError("depth.npy must contain finite, positive depths")

    mask = dilate_person_mask(person_alpha, cfg["m4"]["dilate_px"])
    bg_rgb = rgb.copy()
    bg_depth = inpaint_depth(depth, mask, person_alpha >= 128)
    model, version = "none", "none"
    if mask.any():
        bg_rgb[mask] = 0
        repaired = _inpaint_rgb(bg_rgb, mask)
        bg_rgb[mask] = repaired[mask]
        model, version = "big-lama+opencv-telea", f"LaMa v0.1.0, OpenCV {cv2.__version__}"
    save_rgb(photo_dir / "bg_rgb.png", bg_rgb)
    save_npy(photo_dir / "bg_depth.npy", bg_depth)
    append_meta(photo_dir, "m4", model, version, None, time.perf_counter() - t0)
