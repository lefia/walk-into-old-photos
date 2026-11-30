import json
import math
from pathlib import Path

import numpy as np
import pytest

from src.m2_depth import check_depth, disparity_to_depth, intrinsics, intrinsics_from_fov


def test_disparity_mapping_range_and_order():
    rng = np.random.default_rng(0)
    disp = rng.uniform(0, 10, (64, 96)).astype(np.float32)
    depth = disparity_to_depth(disp, 1.5, 15.0)
    assert depth.dtype == np.float32 and depth.shape == disp.shape
    assert depth.min() >= 1.5 - 1e-4 and depth.max() <= 15.0 + 1e-3
    # larger disparity = closer
    order = np.argsort(disp.ravel())
    assert np.all(np.diff(depth.ravel()[order]) <= 1e-5)
    p2, p98 = np.percentile(disp, [2, 98])
    assert np.allclose(depth[disp <= p2], 15.0, atol=1e-3)
    assert np.allclose(depth[disp >= p98], 1.5, atol=1e-4)


def test_disparity_mapping_linear_in_inverse_depth():
    disp = np.linspace(0, 1, 1001, dtype=np.float32)[None, :]
    depth = disparity_to_depth(disp, 1.5, 15.0)
    p2, p98 = np.percentile(disp, [2, 98])
    s = np.clip((disp - p2) / (p98 - p2), 0, 1)
    assert np.allclose(1 / depth, 1 / 15.0 + s * (1 / 1.5 - 1 / 15.0), atol=1e-5)


def test_disparity_mapping_degenerate():
    depth = disparity_to_depth(np.full((8, 8), 3.0, np.float32), 1.5, 15.0)
    assert depth.dtype == np.float32 and np.all(depth == 15.0)


def test_intrinsics_from_fov():
    K = intrinsics_from_fov(1536, 1000, 55)
    assert K["source"] == "fov" and K["fx"] == K["fy"]
    assert math.isclose(2 * math.degrees(math.atan(768 / K["fx"])), 55)
    assert (K["cx"], K["cy"]) == (768.0, 500.0)


def test_intrinsics_depthpro():
    K = intrinsics(1234.5, 1234.5, 1536, 1000, "depthpro")
    assert K == {"fx": 1234.5, "fy": 1234.5, "cx": 768.0, "cy": 500.0, "source": "depthpro"}


def test_check_depth():
    with pytest.raises(RuntimeError):
        check_depth(np.ones((4, 4)), (4, 5))
    with pytest.raises(RuntimeError):
        check_depth(np.full((4, 4), np.nan), (4, 4))
    d = check_depth(np.zeros((4, 4), np.float16), (4, 4))
    assert d.dtype == np.float32 and np.all(d > 0)


def test_unknown_model(tmp_path):
    from src.common.io import save_rgb
    from src.m2_depth import run
    save_rgb(tmp_path / "restored.png", np.zeros((16, 16, 3), np.uint8))
    with pytest.raises(ValueError):
        run(tmp_path, {"m2": {"model": "nope"}})


GOLDEN = Path(__file__).resolve().parents[1] / "photos" / "golden"


@pytest.mark.skipif(not (GOLDEN / "depth.npy").is_file(),
                    reason="run `uv run python run.py --photo golden --only m1,m2` first")
def test_golden_depth_contract():
    """docs/interfaces.md: depth.npy float32 (H, W) meters > 0; K.json intrinsics of restored.png."""
    from src.common.io import load_rgb
    h, w = load_rgb(GOLDEN / "restored.png").shape[:2]
    depth = np.load(GOLDEN / "depth.npy")
    assert depth.dtype == np.float32 and depth.shape == (h, w)
    assert np.all(np.isfinite(depth)) and depth.min() > 0
    K = json.loads((GOLDEN / "K.json").read_text(encoding="utf-8"))
    assert set(K) == {"fx", "fy", "cx", "cy", "source"}
    assert K["source"] in ("depthpro", "fov")
    assert K["fx"] > 0 and K["fy"] > 0
    assert (K["cx"], K["cy"]) == (w / 2, h / 2)
    if K["source"] == "depthpro":
        assert K["fx"] == K["fy"]
    runs = json.loads((GOLDEN / "meta.json").read_text(encoding="utf-8"))["runs"]
    assert any(r["module"] == "m2" for r in runs)
