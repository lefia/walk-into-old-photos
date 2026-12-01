"""M2 Depth: restored.png -> depth.npy, K.json (docs/spec.md 5, M2).

m2.model = depthpro (default): Apple Depth Pro, metric depth in meters + estimated focal length.
    Weights: checkpoints/depth_pro.pt (repo root, gitignored).
m2.model = depth_anything_v2 (fallback): relative inverse depth, mapped to [near_m, far_m] with the
    2nd/98th-percentile rule in inverse depth; K from m2.fov_deg.

Inference only. The model is freed at the end of run() so the next GPU module has the memory.

Depth preview for humans (not part of the pipeline contract):
    uv run python -m src.m2_depth golden      # -> outputs/depth_preview/golden.png
"""
from __future__ import annotations

import gc
import json
import math
import sys
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import cv2
import numpy as np

from src.common.io import append_meta, load_npy, load_rgb, save_npy, save_rgb

REPO_ROOT = Path(__file__).resolve().parents[1]
DEPTH_PRO_CHECKPOINT = REPO_ROOT / "checkpoints" / "depth_pro.pt"
DEPTH_PRO_URL = "https://ml-site.cdn-apple.com/models/depth-pro/depth_pro.pt"
DAV2_MODEL_ID = "depth-anything/Depth-Anything-V2-Small-hf"
MIN_DEPTH_M = 1e-3  # depth.npy must be > 0; guards against fp16 round-off at the far end


# ---------------------------------------------------------------- pure functions (no model)

def intrinsics(fx: float, fy: float, width: int, height: int, source: str) -> dict:
    """K.json content for an image of size (width, height); principal point at the image center."""
    return {"fx": float(fx), "fy": float(fy), "cx": width / 2.0, "cy": height / 2.0, "source": source}


def intrinsics_from_fov(width: int, height: int, fov_deg: float) -> dict:
    """K from the horizontal field of view: fx = fy = (W/2) / tan(fov/2)."""
    f = (width / 2.0) / math.tan(math.radians(fov_deg) / 2.0)
    return intrinsics(f, f, width, height, "fov")


def disparity_to_depth(disp: np.ndarray, near_m: float, far_m: float) -> np.ndarray:
    """Map relative inverse depth to meters (docs/spec.md M2 fallback).

    s = clip((disp - p2) / (p98 - p2), 0, 1); 1/depth = 1/far + s (1/near - 1/far).
    Larger disp = closer. Degenerate input (p98 - p2 < 1e-6) gives constant far_m.
    """
    disp = np.asarray(disp, dtype=np.float64)
    p2, p98 = np.percentile(disp, [2, 98])
    if p98 - p2 < 1e-6:
        return np.full(disp.shape, far_m, dtype=np.float32)
    s = np.clip((disp - p2) / (p98 - p2), 0.0, 1.0)
    inv = 1.0 / far_m + s * (1.0 / near_m - 1.0 / far_m)
    return (1.0 / inv).astype(np.float32)


def check_depth(depth: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """Contract of depth.npy: float32 (H, W), finite, > 0."""
    depth = np.asarray(depth, dtype=np.float32)
    if depth.shape != shape:
        raise RuntimeError(f"depth shape {depth.shape} != restored.png {shape}")
    if not np.all(np.isfinite(depth)):
        raise RuntimeError("depth has NaN or inf")
    return np.maximum(depth, MIN_DEPTH_M)


# ---------------------------------------------------------------- models

def _device():
    import torch
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def _release_gpu() -> None:
    """Call after `del model` in the caller (a del inside a helper only drops the helper's name)."""
    import torch
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def _pkg_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "unknown"


def depth_pro(img: np.ndarray) -> tuple[np.ndarray, float]:
    """Depth Pro on an RGB uint8 image. Returns (depth in meters float32 (H, W), focal length in px)."""
    import dataclasses

    import depth_pro as dp
    import torch

    if not DEPTH_PRO_CHECKPOINT.is_file():
        raise FileNotFoundError(f"missing {DEPTH_PRO_CHECKPOINT}; download it from {DEPTH_PRO_URL}")
    device = _device()
    precision = torch.half if device.type == "cuda" else torch.float32
    config = dataclasses.replace(dp.depth_pro.DEFAULT_MONODEPTH_CONFIG_DICT,
                                 checkpoint_uri=str(DEPTH_PRO_CHECKPOINT))
    model, transform = dp.create_model_and_transforms(config=config, device=device, precision=precision)
    model.eval()
    try:
        pred = model.infer(transform(img), f_px=None)  # no EXIF on old scans: let the FOV head estimate f
        depth = pred["depth"].float().cpu().numpy()
        f_px = float(pred["focallength_px"].float().cpu())
        del pred
    finally:
        del model, transform
        _release_gpu()
    return depth, f_px


def depth_anything_v2(img: np.ndarray) -> np.ndarray:
    """Depth Anything V2 (Small, transformers) relative inverse depth, float32 (H, W)."""
    import torch
    from PIL import Image
    from transformers import AutoImageProcessor, AutoModelForDepthEstimation

    device = _device()
    processor = AutoImageProcessor.from_pretrained(DAV2_MODEL_ID)
    model = AutoModelForDepthEstimation.from_pretrained(DAV2_MODEL_ID).to(device).eval()
    try:
        h, w = img.shape[:2]
        inputs = processor(images=Image.fromarray(img), return_tensors="pt").to(device)
        with torch.no_grad():
            out = model(**inputs)
        disp = processor.post_process_depth_estimation(out, target_sizes=[(h, w)])[0]["predicted_depth"]
        disp = disp.float().cpu().numpy()
        del out, inputs
    finally:
        del model, processor
        _release_gpu()
    return disp


# ---------------------------------------------------------------- module entry

def run(photo_dir: Path, cfg: dict) -> None:
    t0 = time.time()
    c = cfg["m2"]
    img = load_rgb(photo_dir / "restored.png")
    h, w = img.shape[:2]
    name = c.get("model", "depthpro")
    if name == "depthpro":
        depth, f_px = depth_pro(img)
        K = intrinsics(f_px, f_px, w, h, "depthpro")
        model_id, ver = "apple/ml-depth-pro", _pkg_version("depth-pro")
    elif name == "depth_anything_v2":
        depth = disparity_to_depth(depth_anything_v2(img), c["near_m"], c["far_m"])
        K = intrinsics_from_fov(w, h, c["fov_deg"])
        model_id, ver = DAV2_MODEL_ID, "transformers " + _pkg_version("transformers")
    else:
        raise ValueError(f"unknown m2.model {name!r}; use depthpro or depth_anything_v2")
    save_npy(photo_dir / "depth.npy", check_depth(depth, (h, w)))
    (photo_dir / "K.json").write_text(json.dumps(K, indent=2), encoding="utf-8")
    append_meta(photo_dir, "m2", model_id, ver, None, time.time() - t0)


# ---------------------------------------------------------------- preview (outside the pipeline)

def preview(photo_dir: Path) -> np.ndarray:
    """restored.png | inverse-depth colormap (near = warm), side by side, RGB uint8."""
    img = load_rgb(photo_dir / "restored.png")
    depth = load_npy(photo_dir / "depth.npy")
    inv = 1.0 / depth
    lo, hi = np.percentile(inv, [1, 99])
    u8 = (np.clip((inv - lo) / max(hi - lo, 1e-9), 0, 1) * 255).astype(np.uint8)
    color = cv2.applyColorMap(u8, cv2.COLORMAP_TURBO)[:, :, ::-1]
    K = json.loads((photo_dir / "K.json").read_text(encoding="utf-8"))
    p = np.percentile(depth, [2, 50, 98])
    text = f"{K['source']} fx={K['fx']:.0f}  depth p2/p50/p98 = {p[0]:.2f}/{p[1]:.2f}/{p[2]:.2f} m"
    color = np.ascontiguousarray(color)
    cv2.putText(color, text, (12, 36), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 5, cv2.LINE_AA)
    cv2.putText(color, text, (12, 36), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
    return np.hstack([img, color])


if __name__ == "__main__":
    for photo_id in sys.argv[1:] or ["golden"]:
        out = REPO_ROOT / "outputs" / "depth_preview" / f"{photo_id}.png"
        save_rgb(out, preview(REPO_ROOT / "photos" / photo_id))
        print(out)
