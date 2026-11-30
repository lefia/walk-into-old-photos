"""Walk Into Old Photos: run the pipeline M1..M6 on one photo or on every sample.

    uv run python run.py --photo golden --mode 25d
    uv run python run.py --photo golden --only m4
    uv run python run.py --all --mode 25d          # videos also copied to outputs/videos/

run.py copies samples/<id>/ inputs into photos/<id>/ (gitignored) and runs there.
A photo without a valid source.json is refused (docs/interfaces.md).
--all skips folders whose name starts with "." or "_" (scratch samples).
"""
from __future__ import annotations

import argparse
import importlib
import json
import shutil
import sys
import traceback
from pathlib import Path

from src.common.config import load_config

REPO_ROOT = Path(__file__).resolve().parent
SAMPLES = REPO_ROOT / "samples"
PHOTOS = REPO_ROOT / "photos"
OUTPUTS = REPO_ROOT / "outputs"

MODULES = {
    "m1": "src.m1_prepare",
    "m2": "src.m2_depth",
    "m3": "src.m3_segment",
    "m4": "src.m4_inpaint",
    "m5": "src.m5_motion",
    "m6": "src.m6_camera",
}
ALWAYS_COPIED = ["original.png", "source.json"]
OPTIONAL_COPIED = ["config.yaml", "album.json"]  # stale copies are removed when the sample drops them
# samples/<id>/motion_mask.png is the raw hand-drawn input; photos/<id>/motion_mask.png is M5's output
# (resized, person removed). Copy the raw one only when M5 is about to run, so later runs keep M5's.
RAW_MOTION_MASK = "motion_mask.png"
SOURCE_KEYS = ["title", "url", "author", "year", "license", "retrieved"]
ALLOWED_LICENSES = {"Public domain", "CC0", "CC BY"}


class InputError(Exception):
    """A sample's inputs break the contract in docs/interfaces.md."""


def validate_source(sample_dir: Path) -> dict:
    path = sample_dir / "source.json"
    if not path.is_file():
        raise InputError(f"{sample_dir.name}: missing source.json (public photos only, see docs/interfaces.md)")
    try:
        source = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        raise InputError(f"{sample_dir.name}: cannot read source.json as UTF-8 ({e})") from e
    except json.JSONDecodeError as e:
        raise InputError(f"{sample_dir.name}: source.json is not valid JSON ({e})") from e
    if not isinstance(source, dict):
        raise InputError(f"{sample_dir.name}: source.json must be a JSON object")

    def filled(key: str) -> bool:
        value = source.get(key)
        if key == "year" and isinstance(value, int) and not isinstance(value, bool):
            return True
        return isinstance(value, str) and bool(value.strip())

    missing = [k for k in SOURCE_KEYS if not filled(k)]
    if missing:
        raise InputError(f"{sample_dir.name}: source.json needs non-empty text for {', '.join(missing)}")
    if source["license"] not in ALLOWED_LICENSES:
        raise InputError(
            f"{sample_dir.name}: license {source['license']!r} not allowed; "
            f"use one of {', '.join(sorted(ALLOWED_LICENSES))}")
    return source


def prepare_photo_dir(photo_id: str, plan: list[str] | None = None,
                      samples: Path | None = None, photos: Path | None = None) -> Path:
    """Validate samples/<id>/ and copy its inputs into photos/<id>/. Returns photos/<id>/.

    plan is the list of modules about to run (default: the 25d pipeline). Nothing is written
    until every check has passed.
    """
    plan = module_plan("25d", None) if plan is None else plan
    samples = SAMPLES if samples is None else samples
    photos = PHOTOS if photos is None else photos
    sample_dir = samples / photo_id
    if not sample_dir.is_dir():
        hint = " (samples/golden/ is added by backlog task T-02)" if photo_id == "golden" else ""
        raise InputError(f"no sample folder {sample_dir}{hint}")
    validate_source(sample_dir)
    if not (sample_dir / "original.png").is_file():
        raise InputError(f"{photo_id}: missing original.png")
    if "m5" in plan and not (sample_dir / RAW_MOTION_MASK).is_file():
        raise InputError(f"{photo_id}: dynamic mode needs samples/{photo_id}/{RAW_MOTION_MASK}")
    photo_dir = photos / photo_id
    photo_dir.mkdir(parents=True, exist_ok=True)
    for name in ALWAYS_COPIED:
        shutil.copy2(sample_dir / name, photo_dir / name)
    for name in OPTIONAL_COPIED:
        if (sample_dir / name).is_file():
            shutil.copy2(sample_dir / name, photo_dir / name)
        elif (photo_dir / name).exists():
            (photo_dir / name).unlink()
    if "m5" in plan:
        shutil.copy2(sample_dir / RAW_MOTION_MASK, photo_dir / RAW_MOTION_MASK)
    return photo_dir


def module_plan(mode: str, only: list[str] | None) -> list[str]:
    if only is not None:
        if not only or any(not m for m in only):
            raise SystemExit("--only needs module names, e.g. --only m4 or --only m2,m3")
        unknown = [m for m in only if m not in MODULES]
        if unknown:
            raise SystemExit(f"unknown module(s): {', '.join(unknown)}; choose from {', '.join(MODULES)}")
        return only
    return [m for m in MODULES if m != "m5" or mode == "dynamic"]


def run_photo(photo_id: str, mode: str, only: list[str] | None = None,
              samples: Path | None = None, photos: Path | None = None) -> Path:
    plan = module_plan(mode, only)
    photo_dir = prepare_photo_dir(photo_id, plan, samples, photos)
    try:
        cfg = load_config(photo_dir / "config.yaml")
    except ValueError as e:
        raise InputError(f"{photo_id}: {e}") from e
    cfg["mode"] = mode
    for name in plan:
        print(f"[{photo_id}] {name} ...", flush=True)
        importlib.import_module(MODULES[name]).run(photo_dir, cfg)
    return photo_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--photo", help="sample id under samples/")
    target.add_argument("--all", action="store_true", help="every samples/<id>/")
    parser.add_argument("--mode", choices=["25d", "dynamic"], default="25d")
    parser.add_argument("--only", help="comma-separated modules, e.g. m4 or m2,m3")
    args = parser.parse_args(argv)
    only = [m.strip() for m in args.only.split(",")] if args.only is not None else None
    plan = module_plan(args.mode, only)  # fail on a bad --only before touching photos/

    if args.photo:
        try:
            run_photo(args.photo, args.mode, only)
        except InputError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        return 0

    ids = sorted(p.name for p in SAMPLES.iterdir()
                 if p.is_dir() and not p.name.startswith((".", "_"))) if SAMPLES.is_dir() else []
    if not ids:
        print("error: no samples/<id>/ folders found", file=sys.stderr)
        return 2
    failed = []
    for photo_id in ids:
        try:
            photo_dir = run_photo(photo_id, args.mode, only)
        except Exception as e:  # keep going; report at the end
            failed.append(photo_id)
            print(f"[{photo_id}] FAILED: {e}", file=sys.stderr)
            if not isinstance(e, InputError):
                traceback.print_exc()
            continue
        video = photo_dir / f"out_{args.mode}.mp4"
        if "m6" in plan and video.exists():
            (OUTPUTS / "videos").mkdir(parents=True, exist_ok=True)
            shutil.copy2(video, OUTPUTS / "videos" / f"{photo_id}_{args.mode}.mp4")
    print(f"done: {len(ids) - len(failed)}/{len(ids)} photos ok" + (f"; failed: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
