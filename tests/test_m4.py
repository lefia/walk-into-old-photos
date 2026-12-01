from pathlib import Path

import numpy as np
import pytest

from src.common.config import load_config
from src.common.io import load_gray, load_npy, load_rgb, save_gray, save_npy, save_rgb
from src.common.masks import dilate_person_mask
from src.m4_inpaint import run

GOLDEN = Path(__file__).resolve().parents[1] / "photos" / "golden"


def check_background(photo_dir, dilation):
    rgb = load_rgb(photo_dir / "restored.png")
    depth = load_npy(photo_dir / "depth.npy")
    alpha = load_gray(photo_dir / "person_alpha.png")
    mask = dilate_person_mask(alpha, dilation)
    bg_rgb = load_rgb(photo_dir / "bg_rgb.png")
    bg_depth = np.load(photo_dir / "bg_depth.npy")
    assert bg_rgb.shape == rgb.shape
    assert bg_depth.shape == depth.shape and bg_depth.dtype == np.float32
    assert np.isfinite(bg_depth).all() and (bg_depth > 0).all()
    np.testing.assert_array_equal(bg_rgb[~mask], rgb[~mask])
    np.testing.assert_array_equal(bg_depth[~mask], depth[~mask])
    person = alpha >= 128
    assert (bg_depth[person] >= depth[person]).all()
    return bg_rgb, bg_depth


@pytest.mark.parametrize("has_person", [False, True])
def test_run_sends_only_background_pixels_to_lama(tmp_path, monkeypatch, has_person):
    rgb = np.full((32, 32, 3), 100, dtype=np.uint8)
    depth = np.linspace(1, 3, 32, dtype=np.float32)[None].repeat(32, axis=0)
    alpha = np.zeros((32, 32), dtype=np.uint8)
    if has_person:
        alpha[12:20, 12:20] = 255
        rgb[12:20, 12:20] = [200, 20, 15]
        depth[12:20, 12:20] = 8
        depth[11, 16] = 1
    save_rgb(tmp_path / "restored.png", rgb)
    save_npy(tmp_path / "depth.npy", depth)
    save_gray(tmp_path / "person_alpha.png", alpha)

    calls = []

    def inpaint(image, mask):
        calls.append(True)
        np.testing.assert_array_equal(mask, dilate_person_mask(alpha, 2))
        assert (image[mask] == 0).all()
        np.testing.assert_array_equal(image[~mask], rgb[~mask])
        return np.full_like(image, 120)

    monkeypatch.setattr("src.m4_inpaint._inpaint_rgb", inpaint)
    run(tmp_path, {"m4": {"dilate_px": 2}})
    bg_rgb, bg_depth = check_background(tmp_path, 2)
    assert bool(calls) == has_person
    if has_person:
        assert (bg_rgb[16, 16] == 120).all()
        assert bg_depth[16, 16] == 8
        assert bg_depth[11, 16] > depth[11, 16]


@pytest.mark.skipif(not (GOLDEN / "bg_depth.npy").is_file(), reason="run M4 on golden first")
def test_golden_background_contract():
    cfg = load_config(GOLDEN / "config.yaml")
    check_background(GOLDEN, cfg["m4"]["dilate_px"])
