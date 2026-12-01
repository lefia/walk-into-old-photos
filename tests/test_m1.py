from pathlib import Path

import numpy as np
import pytest

from src.m1_prepare import prepare


@pytest.mark.parametrize("shape", [(1000, 2003, 3), (37, 53, 3), (1536, 1536, 3), (3001, 999, 3)])
def test_prepare_shape_rules(shape):
    out = prepare(np.zeros(shape, np.uint8), 1536)
    h, w = out.shape[:2]
    assert out.dtype == np.uint8 and out.shape[2] == 3
    assert h % 8 == 0 and w % 8 == 0 and max(h, w) <= 1536
    scale = min(1.0, 1536 / max(shape[:2]))
    assert round(shape[0] * scale) - h < 8 and round(shape[1] * scale) - w < 8


def test_denoise_keeps_colour():
    img = np.zeros((16, 16, 3), np.uint8)
    img[..., 0] = 200
    out = prepare(img, 1536, denoise=True)
    assert abs(int(out[8, 8, 0]) - 200) <= 2 and out[8, 8, 2] <= 2


def test_too_small_rejected():
    with pytest.raises(ValueError):
        prepare(np.zeros((5, 40, 3), np.uint8), 1536)


GOLDEN = Path(__file__).resolve().parents[1] / "photos" / "golden"


@pytest.mark.skipif(not (GOLDEN / "restored.png").is_file(),
                    reason="run `uv run python run.py --photo golden --only m1` first")
def test_golden_restored_contract():
    """docs/interfaces.md: restored.png is RGB uint8 (H, W, 3), long side <= 1536, H and W multiples of 8."""
    from src.common.config import load_config
    from src.common.io import load_rgb
    cfg = load_config(GOLDEN / "config.yaml")
    img = load_rgb(GOLDEN / "restored.png")
    h, w = img.shape[:2]
    assert img.dtype == np.uint8 and img.ndim == 3 and img.shape[2] == 3
    assert max(h, w) <= cfg["m1"]["max_long_side"]
    assert h % 8 == 0 and w % 8 == 0
    # same scale + crop rule as prepare(): at most 7 px cropped from the resized original
    oh, ow = load_rgb(GOLDEN / "original.png").shape[:2]
    scale = min(1.0, cfg["m1"]["max_long_side"] / max(oh, ow))
    assert 0 <= round(oh * scale) - h < 8 and 0 <= round(ow * scale) - w < 8


def test_esrgan_not_implemented(tmp_path):
    from src.m1_prepare import run
    with pytest.raises(NotImplementedError):
        run(tmp_path, {"m1": {"max_long_side": 1536, "esrgan": True}})
