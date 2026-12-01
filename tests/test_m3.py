from pathlib import Path

import numpy as np
import pytest

from src.common.io import load_gray, load_rgb, save_rgb
from src.m3_segment import feather_alpha, run

GOLDEN = Path(__file__).resolve().parents[1] / "photos" / "golden"


def test_feather_preserves_person_interior():
    mask = np.zeros((32, 32), dtype=bool)
    mask[8:24, 8:24] = True
    alpha = feather_alpha(mask, radius=4)
    assert alpha.dtype == np.uint8
    assert (alpha[mask] == 255).all()
    assert 0 < alpha[7, 16] < 255
    assert alpha[0, 0] == 0


@pytest.mark.parametrize("has_person", [False, True])
def test_run_uses_yolo_when_sam_fails_or_is_unneeded(tmp_path, monkeypatch, has_person):
    image = np.zeros((32, 32, 3), dtype=np.uint8)
    image[..., 0] = 200
    save_rgb(tmp_path / "restored.png", image)
    detected = np.zeros(image.shape[:2], dtype=bool)
    boxes = []
    if has_person:
        detected[8:24, 8:24] = True
        boxes = [[8.0, 8.0, 24.0, 24.0]]

    def detect(bgr, confidence):
        assert bgr[0, 0].tolist() == [0, 0, 200]
        assert confidence == 0.4
        return detected, boxes

    refine_calls = []

    def refine(bgr, person_boxes):
        refine_calls.append(person_boxes)
        raise RuntimeError("test SAM failure")

    monkeypatch.setattr("src.m3_segment._detect_people", detect)
    monkeypatch.setattr("src.m3_segment._refine_people", refine)
    run(tmp_path, {"m3": {"yolo_conf": 0.4, "feather_px": 4, "refine": "sam2"}})
    assert refine_calls == ([boxes] if has_person else [])
    np.testing.assert_array_equal(load_gray(tmp_path / "person_alpha.png"), feather_alpha(detected, 4))


@pytest.mark.skipif(not (GOLDEN / "person_alpha.png").is_file(), reason="run M3 on golden first")
def test_golden_person_alpha_contract():
    alpha = load_gray(GOLDEN / "person_alpha.png")
    assert alpha.dtype == np.uint8 and alpha.shape == load_rgb(GOLDEN / "restored.png").shape[:2]
    assert (alpha == 255).any()
    assert ((alpha > 0) & (alpha < 255)).any()
