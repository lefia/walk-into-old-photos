from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from src.common.io import load_gray, load_rgb, save_rgb
from src.m3_segment import _detect_people, _refine_people, feather_alpha, run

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


class FakeResult(SimpleNamespace):
    def cpu(self):
        return self


def test_detect_takes_only_small_people_from_the_larger_sizes(monkeypatch):
    torch = pytest.importorskip("torch")
    ultralytics = pytest.importorskip("ultralytics")
    boxes = torch.tensor([[0.0, 0, 10, 80], [50, 0, 60, 20]])  # 80 % and 20 % of the image height
    masks = torch.zeros(2, 100, 100, dtype=torch.bool)
    masks[0, :80, :10], masks[1, :20, 50:60] = True, True
    found = {640: [0], 1536: [0, 1], 2048: []}

    class FakeYOLO:
        def __init__(self, weights):
            pass

        def predict(self, bgr, imgsz, **kwargs):
            i = found[imgsz]
            if not i:
                return [FakeResult(masks=None, boxes=None)]
            return [FakeResult(masks=SimpleNamespace(data=masks[i]),
                               boxes=SimpleNamespace(xyxy=boxes[i], cls=torch.zeros(len(i)),
                                                     conf=torch.full((len(i),), 0.9)))]

    monkeypatch.setattr(ultralytics, "YOLO", FakeYOLO)
    bgr = np.zeros((100, 100, 3), np.uint8)
    mask, people = _detect_people(bgr, 0.4)
    assert people == boxes.tolist()  # the large one from 640 only, the small one from 1536
    np.testing.assert_array_equal(mask, masks.any(0).numpy())
    found[640] = []  # a large person seen only at a larger size is not trusted
    assert _detect_people(bgr, 0.4)[1] == [boxes[1].tolist()]


def test_refine_merges_every_batch(monkeypatch):
    torch = pytest.importorskip("torch")
    ultralytics = pytest.importorskip("ultralytics")
    calls = []

    class FakeSAM:
        def __init__(self, weights):
            pass

        def predict(self, bgr, bboxes, **kwargs):
            calls.append(len(bboxes))
            data = torch.zeros(len(bboxes), *bgr.shape[:2], dtype=torch.bool)
            for i, (x, y, _, _) in enumerate(bboxes):
                data[i, y, x] = True
            return [FakeResult(masks=SimpleNamespace(data=data))]

    monkeypatch.setattr(ultralytics, "SAM", FakeSAM)
    mask = _refine_people(np.zeros((8, 40, 3), np.uint8), [[i, 0, i + 1, 1] for i in range(35)])
    assert calls == [16, 16, 3]
    assert mask.sum() == 35


@pytest.mark.skipif(not (GOLDEN / "person_alpha.png").is_file(), reason="run M3 on golden first")
def test_golden_person_alpha_contract():
    alpha = load_gray(GOLDEN / "person_alpha.png")
    assert alpha.dtype == np.uint8 and alpha.shape == load_rgb(GOLDEN / "restored.png").shape[:2]
    assert (alpha == 255).any()
    assert ((alpha > 0) & (alpha < 255)).any()
