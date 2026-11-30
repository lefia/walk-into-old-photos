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
