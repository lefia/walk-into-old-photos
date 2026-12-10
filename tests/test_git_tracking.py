"""docs/spec.md section 7, criterion 5: git tracks no working files, datasets, weights or videos."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_DIRS = ("photos/", "outputs/", "weights/", "checkpoints/", "data/nyu/")
FORBIDDEN_SUFFIXES = (".mp4", ".pt", ".pth", ".ckpt", ".safetensors", ".onnx")


def forbidden(paths: list[str]) -> list[str]:
    return [p for p in paths if p.lower().startswith(FORBIDDEN_DIRS) or p.lower().endswith(FORBIDDEN_SUFFIXES)]


def test_rule_catches_forbidden_paths():
    bad = ["photos/golden/restored.png", "outputs/a.txt", "weights/x", "checkpoints/big-lama.pt",
           "data/nyu/splits.mat", "docs/Demo.MP4", "eval/model.SafeTensors"]
    good = ["samples/golden/original.png", "src/m6_camera.py", "docs/photos/note.md", "data/readme.md"]
    assert forbidden(bad + good) == bad


def test_git_tracks_no_outputs_weights_or_videos():
    if shutil.which("git") is None or not (REPO_ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True)
    if out.returncode != 0:
        pytest.skip(f"git ls-files failed: {out.stderr.decode(errors='replace').strip()}")
    tracked = [p for p in out.stdout.decode("utf-8").split("\0") if p]
    assert tracked, "git ls-files listed nothing"
    assert forbidden(tracked) == []
