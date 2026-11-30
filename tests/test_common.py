import json

import cv2
import numpy as np

from src.common.config import deep_merge, load_config
from src.common.io import append_meta, load_gray, load_npy, load_rgb, save_gray, save_npy, save_rgb
from src.common.masks import dilate_person_mask


def test_rgb_roundtrip_keeps_channel_order(tmp_path):
    img = np.zeros((16, 24, 3), np.uint8)
    img[..., 0] = 255  # red
    save_rgb(tmp_path / "a.png", img)
    assert np.array_equal(load_rgb(tmp_path / "a.png"), img)
    assert cv2.imread(str(tmp_path / "a.png"))[0, 0].tolist() == [0, 0, 255]  # BGR on disk


def test_load_rgb_gray_and_rgba(tmp_path):
    cv2.imwrite(str(tmp_path / "g.png"), np.full((8, 8), 100, np.uint8))
    g = load_rgb(tmp_path / "g.png")
    assert g.shape == (8, 8, 3) and g.dtype == np.uint8 and (g == 100).all()
    rgba = np.zeros((8, 8, 4), np.uint8)  # fully transparent -> white
    cv2.imwrite(str(tmp_path / "t.png"), rgba)
    assert (load_rgb(tmp_path / "t.png") == 255).all()


def test_gray_and_npy_roundtrip(tmp_path):
    m = (np.arange(64).reshape(8, 8) * 4).astype(np.uint8)
    save_gray(tmp_path / "m.png", m)
    assert np.array_equal(load_gray(tmp_path / "m.png"), m)
    save_npy(tmp_path / "d.npy", np.ones((4, 5), np.float64))
    d = load_npy(tmp_path / "d.npy")
    assert d.dtype == np.float32 and d.shape == (4, 5)


def test_append_meta(tmp_path):
    append_meta(tmp_path, "m1", "x", "1", None, 0.5)
    append_meta(tmp_path, "m2", "y", "2", 0, 1.25)
    runs = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))["runs"]
    assert [r["module"] for r in runs] == ["m1", "m2"]
    assert set(runs[0]) == {"module", "model", "version", "seed", "seconds", "timestamp"}


def test_dilate_person_mask():
    alpha = np.zeros((41, 41), np.uint8)
    alpha[20, 20] = 128
    alpha[0, 0] = 127  # below threshold
    m = dilate_person_mask(alpha, 5)
    assert m.dtype == bool and m[20, 15] and m[20, 25] and not m[20, 26] and not m[0, 0]
    assert dilate_person_mask(alpha, 0).sum() == 1


def test_default_config_keys():
    cfg = load_config()
    assert cfg["mode"] == "25d" and cfg["frames"] == 25 and cfg["fps"] == 8
    for key in ["m1", "m2", "m3", "m4", "m5", "camera", "m6", "eval"]:
        assert isinstance(cfg[key], dict)


def test_per_photo_config_deep_merges(tmp_path):
    (tmp_path / "config.yaml").write_text("camera:\n  path: pan_lr\n", encoding="utf-8")
    cfg = load_config(tmp_path / "config.yaml")
    assert cfg["camera"]["path"] == "pan_lr"
    assert cfg["camera"]["zoom_factor"] == 1.08
    assert deep_merge({"a": {"b": 1, "c": 2}}, {"a": {"b": 3}}) == {"a": {"b": 3, "c": 2}}


def test_coloured_rgba_and_channel_order(tmp_path):
    bgra = np.zeros((4, 4, 4), np.uint8)
    bgra[..., 2] = 255  # red in BGR order
    bgra[..., 3] = 128  # half transparent
    cv2.imwrite(str(tmp_path / "c.png"), bgra)
    rgb = load_rgb(tmp_path / "c.png")
    assert rgb[0, 0].tolist() == [255, 127, 127]  # red over white


def test_uint16_png(tmp_path):
    cv2.imwrite(str(tmp_path / "w.png"), np.full((4, 4, 3), 65535, np.uint16))
    assert (load_rgb(tmp_path / "w.png") == 255).all()


def test_load_gray_colour_and_transparent_mask(tmp_path):
    cv2.imwrite(str(tmp_path / "bgr.png"), np.full((4, 4, 3), 255, np.uint8))
    assert (load_gray(tmp_path / "bgr.png") == 255).all()
    mask = np.zeros((4, 4, 4), np.uint8)
    mask[...] = (255, 255, 255, 0)  # transparent white background
    mask[0, 0] = (255, 255, 255, 255)  # one painted pixel
    cv2.imwrite(str(tmp_path / "m.png"), mask)
    g = load_gray(tmp_path / "m.png")
    assert g[0, 0] == 255 and g[1, 1] == 0


def test_non_ascii_path(tmp_path):
    p = tmp_path / "老照片" / "測試.png"
    img = np.zeros((8, 8, 3), np.uint8)
    img[..., 1] = 99
    save_rgb(p, img)
    assert np.array_equal(load_rgb(p), img)
    save_gray(p.with_name("遮罩.png"), img[..., 1])
    assert (load_gray(p.with_name("遮罩.png")) == 99).all()


def test_errors(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        load_rgb(tmp_path / "nope.png")
    with pytest.raises(ValueError):
        save_rgb(tmp_path / "x.png", np.zeros((4, 4), np.uint8))
    with pytest.raises(ValueError):
        save_gray(tmp_path / "x.png", np.zeros((4, 4, 3), np.uint8))
    with pytest.raises(ValueError):
        dilate_person_mask(np.zeros((4, 4, 3), np.uint8), 2)


def test_append_meta_creates_dir(tmp_path):
    append_meta(tmp_path / "new", "m1", "x", "1", None, 0.1)
    assert (tmp_path / "new" / "meta.json").exists()


def test_dilate_is_elliptical():
    alpha = np.zeros((41, 41), np.uint8)
    alpha[20, 20] = 255
    m = dilate_person_mask(alpha, 5)
    assert m[20, 15] and not m[15, 15]  # a square kernel would cover the corner


def test_default_config_leaf_keys():
    cfg = load_config()
    expected = {
        "m1": {"max_long_side", "denoise", "esrgan"},
        "m2": {"model", "near_m", "far_m", "fov_deg"},
        "m3": {"yolo_conf", "feather_px", "refine"},
        "m4": {"dilate_px"},
        "m5": {"method", "flow_px", "feather_px", "seed", "svd_motion_bucket_id", "svd_max_side"},
        "camera": {"path", "max_translation_ratio", "max_angle_rad", "zoom_factor"},
        "m6": {"mesh_stride", "depth_break_ratio", "crf", "label_text", "label_font"},
        "eval": {"person_diff_threshold", "core_erode_px"},
    }
    for section, keys in expected.items():
        assert set(cfg[section]) == keys, section
