"""Exp 2, T-12: how photo aging changes monocular depth (NYU Depth V2 test split, 654 images).

    uv run --group eval python -m eval.exp2_aging --download --limit 5   # smoke test (2.8 GB download once)
    uv run --group eval python -m eval.exp2_aging                        # full run, resumable

Data: official nyu_depth_v2_labeled.mat + splits.mat in data/nyu/ (gitignored).
Models: Depth Pro and Depth Anything V2, loaded once each, same checkpoints as src/m2_depth.py.
Metrics (Eigen crop, 0.001 < gt < 10 m):
  *_aff  least-squares s * disparity + t = 1 / gt per image; same treatment for both models, so this is
         the one to compare models with
  *_med  median-scaled depth (docs/spec.md section 6)
  *_raw  Depth Pro's metric depth as is, and f_px, its estimated focal length (NYU's is about 519 px)
Writes outputs/eval/exp2/: per_image.csv (checkpoint), results.csv, summary.md, run_meta.json,
aging_samples.png.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np

from eval.aging import COMBINED, CONDITIONS, SINGLE, age
from eval.common import (EVAL_OUT, REPO_ROOT, EvalInputError, fmt, gpu_info, markdown_table, now_iso, pkg_versions,
                         release_gpu, write_csv, write_json)
from src.common.io import save_rgb
from src.m2_depth import DAV2_MODEL_ID, DEPTH_PRO_CHECKPOINT, DEPTH_PRO_URL

DATA_DIR = REPO_ROOT / "data" / "nyu"
NYU_FILES = {
    "nyu_depth_v2_labeled.mat": "http://horatio.cs.nyu.edu/mit/silberman/nyu_depth_v2/nyu_depth_v2_labeled.mat",
    "splits.mat": "http://horatio.cs.nyu.edu/mit/silberman/indoor_seg_sup/splits.mat",
}
MODELS = ("depthpro", "depth_anything_v2")
MIN_DEPTH, MAX_DEPTH = 1e-3, 10.0
EIGEN_CROP = (slice(45, 471), slice(41, 601))
METRICS = ["AbsRel_aff", "d1_aff", "AbsRel_med", "d1_med", "AbsRel_raw", "d1_raw", "f_px"]
REQUIRED = {"depthpro": METRICS, "depth_anything_v2": METRICS[:4]}  # a row without these is incomplete
ROW_FIELDS = ["model", "img_idx", "condition", *METRICS, "end"]  # "end" = 1 proves the line was written whole


# ---------------------------------------------------------------- metrics

def valid_mask(gt: np.ndarray) -> np.ndarray:
    mask = np.zeros(gt.shape, bool)
    mask[EIGEN_CROP] = True
    return mask & (gt > MIN_DEPTH) & (gt < MAX_DEPTH)


def abs_rel(pred: np.ndarray, gt: np.ndarray) -> float:
    return float(np.mean(np.abs(pred - gt) / gt))


def delta_125(pred: np.ndarray, gt: np.ndarray) -> float:
    return float(np.mean(np.maximum(pred / gt, gt / pred) < 1.25))


def _clip(depth: np.ndarray) -> np.ndarray:
    return np.clip(depth, MIN_DEPTH, MAX_DEPTH)


def affine_align(disp: np.ndarray, gt: np.ndarray) -> np.ndarray:
    """Depth from disparity with the best s >= 0, t for s * disp + t = 1 / gt (1D valid pixels).

    Clamping s >= 0 prevents OLS from flipping a near/far-inverted prediction right-side-up.
    """
    inv_gt = 1.0 / gt.astype(np.float64)
    A = np.stack([disp, np.ones_like(disp)], axis=1).astype(np.float64)
    s, t = np.linalg.lstsq(A, inv_gt, rcond=None)[0]
    if s < 0.0:
        s, t = 0.0, float(np.mean(inv_gt))
    return _clip(1.0 / np.maximum(s * disp.astype(np.float64) + t, 1.0 / MAX_DEPTH))


def median_align(depth: np.ndarray, gt: np.ndarray) -> np.ndarray:
    return _clip(depth.astype(np.float64) * float(np.median(gt)) / float(np.median(depth)))


def relative_depth(disp: np.ndarray) -> np.ndarray:
    """1 / disparity; the farthest 2 % are clamped, where the disparity goes to 0 (as in src/m2_depth.py)."""
    return 1.0 / np.maximum(disp.astype(np.float64), max(float(np.percentile(disp, 2)), 1e-6))


def score(pred: dict, gt: np.ndarray) -> dict:
    """pred: {"disp"} (relative model) or {"depth", "f_px"} (metric model), both (H, W)."""
    ok = valid_mask(gt)
    if not ok.any():
        raise ValueError("no valid ground-truth depth")
    g = gt[ok].astype(np.float64)
    metric = "depth" in pred
    if metric:
        depth = np.maximum(pred["depth"][ok].astype(np.float64), MIN_DEPTH)
        disp = 1.0 / depth
    else:
        disp = pred["disp"][ok].astype(np.float64)
        depth = relative_depth(disp)
    aff, med = affine_align(disp, g), median_align(depth, g)
    out = {"AbsRel_aff": abs_rel(aff, g), "d1_aff": delta_125(aff, g),
           "AbsRel_med": abs_rel(med, g), "d1_med": delta_125(med, g)}
    if metric:
        raw = _clip(depth)
        out.update(AbsRel_raw=abs_rel(raw, g), d1_raw=delta_125(raw, g), f_px=float(pred["f_px"]))
    return out


# ---------------------------------------------------------------- NYU Depth V2

def image_hwc(a: np.ndarray) -> np.ndarray:
    """h5py shows a MATLAB (H, W, 3) image as (3, W, H)."""
    return np.ascontiguousarray(np.transpose(a, (2, 1, 0)))


def depth_hw(a: np.ndarray) -> np.ndarray:
    """h5py shows a MATLAB (H, W) array as (W, H)."""
    return np.ascontiguousarray(a.T)


def select_images(test_idx: np.ndarray, limit: int | None, seed: int) -> list[int]:
    """Sorted dataset indices: all of them, or a seeded random subset (neighbours are the same room)."""
    if limit is not None and limit < 1:
        raise EvalInputError("--limit must be at least 1")
    if limit is None or limit >= len(test_idx):
        return sorted(int(i) for i in test_idx)
    pick = np.random.default_rng(seed).choice(len(test_idx), size=limit, replace=False)
    return sorted(int(test_idx[i]) for i in pick)


class NYUDepthV2:
    """Test split of the official .mat files. nyu[i] -> (RGB uint8 (480, 640, 3), depth in m (480, 640))."""

    def __init__(self, data_dir: Path, depth_key: str):
        import h5py
        from scipy.io import loadmat
        missing = [n for n in NYU_FILES if not (data_dir / n).is_file()]
        if missing:
            raise EvalInputError(f"missing {', '.join(missing)} in {data_dir}; pass --download, or fetch from "
                                 + " and ".join(NYU_FILES[n] for n in missing))
        self.test_idx = loadmat(str(data_dir / "splits.mat"))["testNdxs"].ravel().astype(int) - 1  # MATLAB is 1-based
        self.file = h5py.File(data_dir / "nyu_depth_v2_labeled.mat", "r")
        self.images, self.depths = self.file["images"], self.file[depth_key]

    def __getitem__(self, i: int) -> tuple[np.ndarray, np.ndarray]:
        return image_hwc(self.images[i]), depth_hw(self.depths[i]).astype(np.float32)

    def close(self) -> None:
        self.file.close()


def download(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, url in NYU_FILES.items():
        path = data_dir / name
        if path.is_file():
            continue
        part = path.with_name(name + ".part")
        with urllib.request.urlopen(url, timeout=60) as r, part.open("wb") as f:
            total, got, shown = int(r.headers.get("Content-Length") or 0), 0, 0
            while chunk := r.read(1 << 20):
                f.write(chunk)
                got += len(chunk)
                if got - shown >= 100 << 20:
                    shown = got
                    print(f"{name}: {got >> 20} / {total >> 20} MB", flush=True)
        if total and got != total:
            raise EvalInputError(f"{name}: got {got} of {total} bytes; run --download again")
        part.replace(path)


# ---------------------------------------------------------------- models (one load per model)

class DepthProModel:
    def __init__(self):
        import dataclasses

        import depth_pro as dp
        import torch
        if not DEPTH_PRO_CHECKPOINT.is_file():
            raise EvalInputError(f"missing {DEPTH_PRO_CHECKPOINT}; download it from {DEPTH_PRO_URL}")
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        config = dataclasses.replace(dp.depth_pro.DEFAULT_MONODEPTH_CONFIG_DICT,
                                     checkpoint_uri=str(DEPTH_PRO_CHECKPOINT))
        self.model, self.transform = dp.create_model_and_transforms(
            config=config, device=device, precision=torch.half if device.type == "cuda" else torch.float32)
        self.model.eval()

    def predict(self, img: np.ndarray) -> dict:
        pred = self.model.infer(self.transform(img), f_px=None)
        return {"depth": pred["depth"].float().cpu().numpy(), "f_px": float(pred["focallength_px"].float().cpu())}


class DepthAnythingModel:
    def __init__(self):
        import torch
        from transformers import AutoImageProcessor, AutoModelForDepthEstimation
        self.torch = torch
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.processor = AutoImageProcessor.from_pretrained(DAV2_MODEL_ID)
        self.model = AutoModelForDepthEstimation.from_pretrained(DAV2_MODEL_ID).to(self.device).eval()

    def predict(self, img: np.ndarray) -> dict:
        from PIL import Image
        inputs = self.processor(images=Image.fromarray(img), return_tensors="pt").to(self.device)
        with self.torch.no_grad():
            out = self.model(**inputs)
        disp = self.processor.post_process_depth_estimation(out, target_sizes=[img.shape[:2]])[0]["predicted_depth"]
        return {"disp": disp.float().cpu().numpy()}


LOADERS = {"depthpro": DepthProModel, "depth_anything_v2": DepthAnythingModel}


# ---------------------------------------------------------------- resumable per-image rows

def row_key(row: dict) -> tuple[str, int, str]:
    return row["model"], int(row["img_idx"]), row["condition"]


def read_rows(path: Path) -> dict[tuple, dict]:
    """Complete rows of per_image.csv. A line cut off by a crash is dropped and computed again."""
    rows: dict[tuple, dict] = {}
    if not path.is_file():
        return rows
    with path.open(newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            try:
                if raw["end"] != "1" or raw["condition"] not in CONDITIONS:
                    continue
                row = {"model": raw["model"], "img_idx": int(raw["img_idx"]), "condition": raw["condition"],
                       **{m: float(raw[m]) if raw[m] else None for m in METRICS}, "end": 1}
                if any(row[m] is None for m in REQUIRED[row["model"]]):
                    continue
            except (TypeError, ValueError, KeyError):
                continue
            rows[row_key(row)] = row
    return rows


def start_checkpoint(out: Path, settings: dict, overwrite: bool) -> dict[tuple, dict]:
    """Rows to keep. Refuses to mix rows made with other settings."""
    out.mkdir(parents=True, exist_ok=True)
    csv_path, settings_path = out / "per_image.csv", out / "settings.json"
    rows: dict[tuple, dict] = {}
    if not overwrite and csv_path.is_file():
        old = json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.is_file() else None
        if old != settings:
            raise EvalInputError(f"{csv_path} was made with {old}, now {settings}; pass --overwrite to start again "
                                 "or --output for another folder")
        rows = read_rows(csv_path)
    write_json(settings_path, settings)
    write_csv(csv_path, list(rows.values()), ROW_FIELDS)
    return rows


# ---------------------------------------------------------------- report

def summarize(rows: dict[tuple, dict], models: list[str], images: list[int], conditions: list[str]) -> list[dict]:
    """Mean over images per (model, condition), plus the change from the same model on clean images."""
    out = []
    for model in models:
        clean_f = {i: rows[model, i, "clean"]["f_px"] for i in images if (model, i, "clean") in rows}
        base = None
        for cond in conditions:
            got = [rows[model, i, cond] for i in images if (model, i, cond) in rows]
            if not got:
                continue
            row = {"model": model, "condition": cond, "n": len(got)}
            for m in METRICS:
                vals = [r[m] for r in got if r[m] is not None]
                row[m] = float(np.mean(vals)) if vals else None
            drift = [abs(r["f_px"] / clean_f[r["img_idx"]] - 1) for r in got if r["f_px"] and clean_f.get(r["img_idx"])]
            row["f_drift_pct"] = 100 * float(np.mean(drift)) if drift else None
            base = row if cond == "clean" else base
            row["AbsRel_aff_vs_clean_pct"] = 100 * (row["AbsRel_aff"] / base["AbsRel_aff"] - 1) \
                if base and base["AbsRel_aff"] else None
            out.append(row)
    return out


def build_summary(results: list[dict], n_images: int, seed: int, depth_key: str) -> str:
    parts = ["# Experiment 2: photo aging vs depth", "",
             f"NYU Depth V2 test split, {n_images} images, seed {seed}, ground truth `{depth_key}`, Eigen crop, "
             f"{MIN_DEPTH} < gt < {MAX_DEPTH:g} m.", ""]
    for model in dict.fromkeys(r["model"] for r in results):
        metric = model == "depthpro"
        header = ["condition", "n", "AbsRel aff ↓", "vs clean", "δ<1.25 aff ↑", "AbsRel med ↓", "δ<1.25 med ↑"]
        header += ["AbsRel raw ↓", "δ<1.25 raw ↑", "f (px)", "f drift"] if metric else []
        body = []
        for r in (r for r in results if r["model"] == model):
            change, drift = r["AbsRel_aff_vs_clean_pct"], r["f_drift_pct"]
            line = [r["condition"], str(r["n"]), fmt(r["AbsRel_aff"], 4), "–" if change is None else f"{change:+.1f}%",
                    fmt(r["d1_aff"], 4), fmt(r["AbsRel_med"], 4), fmt(r["d1_med"], 4)]
            if metric:
                line += [fmt(r["AbsRel_raw"], 4), fmt(r["d1_raw"], 4), fmt(r["f_px"], 1),
                         "–" if drift is None else f"{drift:.1f}%"]
            body.append(line)
        parts += [f"## {model}", "", markdown_table(header, body), ""]
    parts += ["## Notes", "",
              "- Compare the two models with **aff** only: both get the same per-image scale-and-shift fit in "
              "disparity. `med` favours a metric model, since Depth Anything V2's disparity also has an unknown shift.",
              "- `raw` is Depth Pro's metric depth without any fit; it also contains the error of the estimated focal "
              "length (`f`, true value about 519 px; `f drift` = mean change from the same image when clean).", ""]
    return "\n".join(parts)


def aging_grid(img: np.ndarray, seed: int, img_idx: int) -> np.ndarray:
    tiles = []
    for cond in CONDITIONS:
        tile = age(img, cond, seed, img_idx)
        cv2.putText(tile, cond, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 5, cv2.LINE_AA)
        cv2.putText(tile, cond, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
        tiles.append(tile)
    return np.vstack([np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)])


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-dir", type=Path, default=DATA_DIR)
    p.add_argument("--download", action="store_true", help="fetch the official .mat files if missing")
    p.add_argument("--models", nargs="+", choices=MODELS, default=list(MODELS))
    p.add_argument("--conditions", nargs="+", choices=CONDITIONS, default=list(CONDITIONS))
    p.add_argument("--limit", type=int, help="seeded random subset of N test images")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--depth-key", choices=["depths", "rawDepths"], default="depths",
                   help="depths = inpainted ground truth (default); rawDepths = sensor only")
    p.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True,
                   help="continue from per_image.csv (default)")
    p.add_argument("--overwrite", action="store_true", help="same as --no-resume")
    p.add_argument("--output", type=Path, default=EVAL_OUT / "exp2")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    t0 = time.time()
    models = [m for m in MODELS if m in args.models]
    conditions = [c for c in CONDITIONS if c in args.conditions]
    nyu = None
    try:
        if args.download:
            download(args.data_dir)
        nyu = NYUDepthV2(args.data_dir, args.depth_key)
        images = select_images(nyu.test_idx, args.limit, args.seed)
        rows = start_checkpoint(args.output, {"seed": args.seed, "depth_key": args.depth_key,
                                              "aging": {"single": SINGLE, "combined": COMBINED}},
                                args.overwrite or not args.resume)
        save_rgb(args.output / "aging_samples.png", aging_grid(nyu[images[0]][0], args.seed, images[0]))
        for name in models:
            todo = {i: [c for c in conditions if (name, i, c) not in rows] for i in images}
            todo = {i: cs for i, cs in todo.items() if cs}
            print(f"{name}: {sum(map(len, todo.values()))} of {len(images) * len(conditions)} to do", flush=True)
            if not todo:
                continue
            model = None
            try:
                model = LOADERS[name]()
                with (args.output / "per_image.csv").open("a", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, ROW_FIELDS)
                    for n, (i, conds) in enumerate(todo.items(), 1):
                        img, gt = nyu[i]
                        for cond in conds:
                            row = {"model": name, "img_idx": i, "condition": cond, **dict.fromkeys(METRICS),
                                   **score(model.predict(age(img, cond, args.seed, i)), gt), "end": 1}
                            writer.writerow(row)
                            rows[row_key(row)] = row
                        f.flush()
                        if n % 25 == 0 or n == len(todo):
                            print(f"{name}: {n}/{len(todo)} images, {time.time() - t0:.0f} s", flush=True)
            finally:
                model = None
                release_gpu()
    except EvalInputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    finally:
        if nyu is not None:
            nyu.close()

    results = summarize(rows, models, images, conditions)
    write_csv(args.output / "results.csv", results,
              ["model", "condition", "n", *METRICS, "f_drift_pct", "AbsRel_aff_vs_clean_pct"])
    (args.output / "summary.md").write_text(build_summary(results, len(images), args.seed, args.depth_key),
                                            encoding="utf-8")
    write_json(args.output / "run_meta.json", {
        "timestamp": now_iso(), "seconds_this_run": round(time.time() - t0, 1), **gpu_info(), "seed": args.seed,
        "depth_key": args.depth_key, "n_images": len(images), "images": images, "models": models,
        "conditions": conditions,
        "checkpoints": {"depthpro": DEPTH_PRO_CHECKPOINT.name, "depth_anything_v2": DAV2_MODEL_ID},
        "versions": pkg_versions("torch", "transformers", "depth-pro", "opencv-python-headless", "numpy")})
    print(args.output / "summary.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
