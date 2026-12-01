import json

import numpy as np

from src.common.config import load_config
from src.common.io import load_gray, load_rgb, save_gray, save_rgb
from src.common.masks import dilate_person_mask
from src.m5_motion import procedural_frames, run


def test_run_resizes_and_excludes_mask_and_preserves_pixels_outside(tmp_path):
    cfg = load_config()
    cfg["frames"] = 6
    cfg["m4"]["dilate_px"] = 2
    cfg["m5"]["feather_px"] = 4
    background = np.random.default_rng(1).integers(0, 256, (16, 24, 3), dtype=np.uint8)
    alpha = np.zeros((16, 24), dtype=np.uint8)
    alpha[5:9, 8:12] = 255
    drawn = np.zeros((4, 6), dtype=np.uint8)
    drawn[1:4, 1:5] = 255
    save_rgb(tmp_path / "bg_rgb.png", background)
    save_gray(tmp_path / "person_alpha.png", alpha)
    save_gray(tmp_path / "motion_mask.png", drawn)

    run(tmp_path, cfg)

    mask = load_gray(tmp_path / "motion_mask.png")
    resized = np.repeat(np.repeat(drawn > 0, 4, axis=0), 4, axis=1)
    expected = resized & ~dilate_person_mask(alpha, 2)
    np.testing.assert_array_equal(mask, expected.astype(np.uint8) * 255)
    frames = sorted((tmp_path / "bg_frames").glob("*.png"))
    assert [frame.name for frame in frames] == [f"{i:04d}.png" for i in range(6)]
    moved = False
    for path in frames:
        frame = load_rgb(path)
        assert frame.shape == background.shape and frame.dtype == np.uint8
        np.testing.assert_array_equal(frame[~expected], background[~expected])
        moved |= bool(np.any(frame[expected] != background[expected]))
    assert moved
    meta = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert meta["runs"][-1]["module"] == "m5"
    assert meta["runs"][-1]["model"] == "procedural"


def test_triangle_blend_samples_both_phases_with_wrap():
    background = np.random.default_rng(2).integers(0, 256, (4, 12, 3), dtype=np.uint8)
    mask = np.ones(background.shape[:2], dtype=bool)
    frames = list(procedural_frames(background, mask, 4, np.array([8, 4], np.float32), 0))
    halfway = np.roll(background, (2, 4), axis=(0, 1))
    quarter = np.roll(background, (1, 2), axis=(0, 1))
    three_quarters = np.roll(background, (3, 6), axis=(0, 1))
    blended = np.rint((quarter.astype(np.float32) + three_quarters) / 2).astype(np.uint8)
    np.testing.assert_array_equal(frames[0], halfway)
    np.testing.assert_array_equal(frames[1], blended)
    np.testing.assert_array_equal(frames[2], halfway)
    np.testing.assert_array_equal(frames[3], blended)


def test_loop_is_continuous_where_each_texture_wraps():
    background = np.random.default_rng(3).integers(0, 256, (8, 16, 3), dtype=np.uint8)
    mask = np.ones(background.shape[:2], dtype=bool)
    frames = list(procedural_frames(background, mask, 256, np.array([8, 0], np.float32), 0))
    for before, after in ((-1, 0), (127, 128)):
        assert np.max(np.abs(frames[before].astype(np.int16) - frames[after])) <= 12


def test_feather_is_inward_and_full_opacity_in_the_center():
    background = np.random.default_rng(4).integers(0, 256, (16, 20, 3), dtype=np.uint8)
    mask = np.zeros(background.shape[:2], dtype=bool)
    mask[3:13, 4:16] = True
    flow = np.array([8, 0], dtype=np.float32)
    hard = next(procedural_frames(background, mask, 1, flow, 0))
    soft = next(procedural_frames(background, mask, 1, flow, 4))
    np.testing.assert_array_equal(soft[~mask], background[~mask])
    np.testing.assert_array_equal(soft[8, 10], hard[8, 10])
    expected_edge = np.rint(0.75 * background[3, 8] + 0.25 * hard[3, 8])
    np.testing.assert_array_equal(soft[3, 8], expected_edge)


def test_empty_mask_is_static_and_shorter_run_removes_stale_frames(tmp_path):
    cfg = load_config()
    cfg["frames"] = 3
    background = np.random.default_rng(5).integers(0, 256, (8, 8, 3), dtype=np.uint8)
    save_rgb(tmp_path / "bg_rgb.png", background)
    save_gray(tmp_path / "person_alpha.png", np.full((8, 8), 255, dtype=np.uint8))
    save_gray(tmp_path / "motion_mask.png", np.full((2, 2), 255, dtype=np.uint8))
    run(tmp_path, cfg)

    cfg["frames"] = 1
    run(tmp_path, cfg)

    assert not load_gray(tmp_path / "motion_mask.png").any()
    frames = list((tmp_path / "bg_frames").glob("*.png"))
    assert [path.name for path in frames] == ["0000.png"]
    np.testing.assert_array_equal(load_rgb(frames[0]), background)
