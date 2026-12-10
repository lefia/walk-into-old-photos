"""Shared helpers for the eval/ scripts: input guards, GPU info, result files."""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from run import validate_source
from src.common.config import load_config
from src.m2_depth import DAV2_MODEL_ID

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLES = REPO_ROOT / "samples"
PHOTOS = REPO_ROOT / "photos"
EVAL_OUT = REPO_ROOT / "outputs" / "eval"
SVD_DIR = EVAL_OUT / "exp1a_svd"

# The 8 USR showcase photos (same list as src/album3d.py) and the ones with a dynamic version.
SHOWCASE = ["golden", "kensei-bike", "kensei-veranda", "taihei-restaurant", "river-fishermen",
            "taroko-gorge", "market-entrance", "taroko-field-trip"]
DYNAMIC_SUBSET = ["river-fishermen", "taroko-gorge", "taroko-field-trip"]

# m2.model -> (K.json source, model id that M2 writes into meta.json)
M2_EVIDENCE = {"depthpro": ("depthpro", "apple/ml-depth-pro"), "depth_anything_v2": ("fov", DAV2_MODEL_ID)}


class EvalInputError(Exception):
    """An input is missing or not fit for a reported result."""


# ---------------------------------------------------------------- input guards

def validate_public_sample(sample_dir: Path) -> dict:
    """source.json of a public sample; raises run.InputError otherwise (same check as run.py)."""
    return validate_source(Path(sample_dir))


def check_photo_m2_model(sample_dir: Path, photo_dir: Path, allow_mismatch: bool = False) -> dict:
    """Audit that photos/<id>/ was made with the M2 model that samples/<id>/config.yaml asks for.

    A local photos/ folder may hold Depth Anything V2 depth everywhere; results from it must not be
    published as the official (mostly Depth Pro) ones. Raises EvalInputError unless allow_mismatch.
    """
    sample_dir, photo_dir = Path(sample_dir), Path(photo_dir)
    expected = load_config(sample_dir / "config.yaml")["m2"]["model"]
    if expected not in M2_EVIDENCE:
        raise EvalInputError(f"{sample_dir.name}: unknown m2.model {expected!r}")
    for name in ("K.json", "meta.json"):
        if not (photo_dir / name).is_file():
            raise EvalInputError(f"{sample_dir.name}: missing photos/{photo_dir.name}/{name}; "
                                 "run the pipeline on this photo first")
    k_source = json.loads((photo_dir / "K.json").read_text(encoding="utf-8")).get("source")
    runs = json.loads((photo_dir / "meta.json").read_text(encoding="utf-8")).get("runs", [])
    actual = next((r.get("model") for r in reversed(runs) if r.get("module") == "m2"), None)
    want_source, want_model = M2_EVIDENCE[expected]
    match = k_source == want_source and actual == want_model
    if not match and not allow_mismatch:
        raise EvalInputError(
            f"{sample_dir.name}: photos/ was made with M2 model {actual!r} (K.json source {k_source!r}), but the "
            f"official config is m2.model={expected}. Re-run `uv run python run.py --photo {sample_dir.name}` on the "
            "lab server, or pass --allow-m2-mismatch for a local smoke test (do not report those numbers).")
    return {"expected_m2": expected, "m2_model": actual, "k_source": k_source, "match": match}


def resolve_photo_ids(photos: list[str] | None, use_all: bool) -> list[str]:
    if photos:
        return photos
    if use_all:
        return sorted(p.name for p in SAMPLES.iterdir() if p.is_dir() and not p.name.startswith((".", "_")))
    return list(SHOWCASE)


def add_photo_args(parser) -> None:
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--photos", nargs="+", metavar="ID", help="sample ids (default: the 8 USR showcase photos)")
    group.add_argument("--all", action="store_true", help="every samples/<id>/")
    parser.add_argument("--allow-m2-mismatch", action="store_true",
                        help="local smoke tests only: accept photos/ made with another M2 model")


# ---------------------------------------------------------------- environment

def pkg_versions(*names: str) -> dict:
    out = {}
    for name in names:
        try:
            out[name] = version(name)
        except PackageNotFoundError:
            out[name] = None
    return out


def gpu_info() -> dict:
    import torch
    if not torch.cuda.is_available():
        return {"device": "cpu", "gpu": None}
    free, total = torch.cuda.mem_get_info()
    return {"device": "cuda", "gpu": torch.cuda.get_device_name(), "free_vram_gib": round(free / 2 ** 30, 2),
            "total_vram_gib": round(total / 2 ** 30, 2)}


def release_gpu() -> None:
    """Call after dropping every reference to the model."""
    import gc

    import torch
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- result files

def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def fmt(x, digits: int = 3) -> str:
    if x is None or x == "" or (isinstance(x, float) and not math.isfinite(x)):
        return "–"
    return f"{x:.{digits}f}" if isinstance(x, float) else str(x)


def markdown_table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])
