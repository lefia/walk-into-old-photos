"""docs/interfaces.md contract on real pipeline outputs that the per-module tests do not cover.

Golden: the M6 files and meta.json. Dynamic samples: M5's motion_mask.png and bg_frames/ (golden has no
motion mask). photos/ is gitignored, so each test skips until the pipeline has run on that photo.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import pytest

from src.common.config import load_config
from src.common.io import load_gray, load_rgb
from src.common.masks import dilate_person_mask
from src.m6_camera import PATHS

PHOTOS = Path(__file__).resolve().parents[1] / "photos"
GOLDEN = PHOTOS / "golden"
DYNAMIC_IDS = ["river-fishermen", "taroko-field-trip", "taroko-gorge"]
CAMERA_KEYS = {"path", "frames", "fps", "max_translation_ratio", "max_angle_rad", "zoom_factor", "d_ref"}


def need(photo_dir: Path, *names: str) -> None:
    missing = [n for n in names if not (photo_dir / n).exists()]
    if missing:
        pytest.skip(f"photos/{photo_dir.name}/ has no {', '.join(missing)} (run the pipeline first)")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- golden: M6 files + meta.json

def test_golden_camera_json():
    need(GOLDEN, "camera.json")
    cam = read_json(GOLDEN / "camera.json")
    assert set(cam) == CAMERA_KEYS
    assert cam["path"] in PATHS
    assert isinstance(cam["frames"], int) and cam["frames"] >= 1
    assert cam["fps"] > 0
    assert 0 <= cam["max_translation_ratio"] < 1
    assert 0 <= cam["max_angle_rad"] < math.pi / 2
    assert cam["zoom_factor"] >= 1
    assert math.isfinite(cam["d_ref"]) and cam["d_ref"] > 0


def test_golden_poses():
    need(GOLDEN, "poses.npy", "camera.json")
    poses = np.load(GOLDEN / "poses.npy")
    assert poses.dtype == np.float32
    assert poses.shape == (read_json(GOLDEN / "camera.json")["frames"], 4, 4)
    assert np.isfinite(poses).all()
    assert np.allclose(poses[0], np.eye(4), atol=1e-6)
    assert np.allclose(poses[:, 3], [0, 0, 0, 1])


def test_golden_video():
    need(GOLDEN, "out_25d.mp4", "camera.json", "restored.png")
    cam = read_json(GOLDEN / "camera.json")
    h, w = load_rgb(GOLDEN / "restored.png").shape[:2]
    assert (GOLDEN / "out_25d.mp4").stat().st_size > 0
    reader = imageio_ffmpeg.read_frames(str(GOLDEN / "out_25d.mp4"))
    meta = next(reader)
    assert meta["codec"] == "h264" and meta["pix_fmt"].startswith("yuv420p")
    assert tuple(meta["size"]) == (w, h)
    assert meta["fps"] == pytest.approx(cam["fps"])
    frames = list(reader)
    assert len(frames) == cam["frames"]
    assert all(len(f) == h * w * 3 for f in frames)


def test_golden_meta_json():
    need(GOLDEN, "meta.json", "out_25d.mp4")
    meta = read_json(GOLDEN / "meta.json")
    assert isinstance(meta["runs"], list)
    assert {"m1", "m2", "m3", "m4", "m6"} <= {r["module"] for r in meta["runs"]}
    for r in meta["runs"]:
        assert set(r) == {"module", "model", "version", "seed", "seconds", "timestamp"}
        assert isinstance(r["seconds"], (int, float)) and r["seconds"] >= 0
        assert r["seed"] is None or isinstance(r["seed"], int)


# ---------------------------------------------------------------- dynamic samples: M5 files

@pytest.mark.parametrize("photo_id", DYNAMIC_IDS)
def test_dynamic_background_contract(photo_id):
    photo_dir = PHOTOS / photo_id
    # bg_frames first: before M5 runs, photos/<id>/motion_mask.png is still the raw hand-drawn input
    need(photo_dir, "bg_frames/0000.png", "motion_mask.png", "person_alpha.png", "bg_rgb.png")
    cfg = load_config(photo_dir / "config.yaml")
    bg = load_rgb(photo_dir / "bg_rgb.png")
    alpha = load_gray(photo_dir / "person_alpha.png")
    mask = load_gray(photo_dir / "motion_mask.png")

    assert mask.dtype == np.uint8 and mask.shape == bg.shape[:2] == alpha.shape
    assert set(np.unique(mask)) <= {0, 255} and mask.any()
    assert not (mask.astype(bool) & dilate_person_mask(alpha, cfg["m4"]["dilate_px"])).any()

    frames = sorted((photo_dir / "bg_frames").glob("*.png"))
    assert [f.name for f in frames] == [f"{i:04d}.png" for i in range(cfg["frames"])]
    still = mask == 0
    for path in frames:
        frame = load_rgb(path)
        assert frame.dtype == np.uint8 and frame.shape == bg.shape
        assert np.array_equal(frame[still], bg[still]), f"{path.name} changes pixels outside motion_mask"
