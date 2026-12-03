"""Shared fixtures. Synthetic sample only: no real photo is needed for these tests.

Tests that check real golden outputs (photos/golden/) skip until the pipeline has run there:
uv run python run.py --photo golden --mode 25d
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

VALID_SOURCE = {
    "title": "Synthetic test card",
    "url": "https://example.org/synthetic",
    "author": "test suite",
    "year": "2026",
    "license": "CC0",
    "retrieved": "2026-11-30",
}


def write_sample(samples: Path, photo_id: str, size=(1000, 2003), source: dict | None = VALID_SOURCE) -> Path:
    d = samples / photo_id
    d.mkdir(parents=True)
    h, w = size
    img = np.zeros((h, w, 3), np.uint8)
    img[..., 2] = 200  # BGR on disk: pure red in RGB
    cv2.imwrite(str(d / "original.png"), img)
    if source is not None:
        (d / "source.json").write_text(json.dumps(source), encoding="utf-8")
    return d


@pytest.fixture
def roots(tmp_path):
    samples, photos = tmp_path / "samples", tmp_path / "photos"
    samples.mkdir()
    return samples, photos
