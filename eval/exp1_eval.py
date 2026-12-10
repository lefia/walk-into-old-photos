"""Exp 1, T-13: full-generative (a) vs 2.5D (b) vs dynamic (c) on public photos.

    CUDA_VISIBLE_DEVICES=<id> uv run --group eval python -m eval.exp1_eval     # 8 showcase photos
    ... python -m eval.exp1_eval --all

Versions: (a) svd     outputs/eval/exp1a_svd/<id>.mp4 ("not run" if missing)
          (b) 25d     photos/<id>/out_25d.mp4
          (c) dynamic photos/<id>/out_dynamic.mp4
Metrics:  ArcFace cosine of each tracked face vs the same face in restored.png; person-region change
          (docs/spec.md section 7, criterion 3); RAFT warping error between consecutive frames.
Writes outputs/eval/exp1/: results.csv, faces.csv, summary.md, comparisons/<id>.png, run_meta.json.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

from eval.common import (DYNAMIC_SUBSET, EVAL_OUT, PHOTOS, SAMPLES, SVD_DIR, EvalInputError, add_photo_args,
                         check_photo_m2_model, fmt, gpu_info, is_number, markdown_table, now_iso, pkg_versions,
                         release_gpu, resolve_photo_ids, validate_public_sample, write_csv, write_json)
from run import InputError
from src.common.config import load_config
from src.common.io import load_gray, load_rgb, save_rgb
from src.m6_camera import encode_mp4, person_homographies, render_frames, warp_person

VERSIONS = ("svd", "25d", "dynamic")
TITLES = {"svd": "(a) full generative (SVD)", "25d": "(b) 2.5D", "dynamic": "(c) dynamic"}
FACE_MODEL = "buffalo_l"
DET_SIZE = (1280, 1280)
MIN_FACE_PX = 24  # reference faces below this height are too small for ArcFace: untestable, not a miss
FIELDS = ["photo", "version", "status", "note", "n_frames", "n_ref_faces", "n_untestable_faces",
          "ref_face_height_px", "arcface_mean", "arcface_min", "face_det_rate", "person_mae_pre",
          "person_mae_decoded", "raft_warp_err", "mean_flow_px", "raft_valid_frac"]
FACE_FIELDS = ["photo", "version", "face", "ref_face_height_px", "testable", "arcface_mean", "arcface_min",
               "face_det_rate"]


# ---------------------------------------------------------------- video

def read_video(path: Path) -> np.ndarray:
    """All frames of an MP4 as uint8 (N, H, W, 3) RGB."""
    import imageio_ffmpeg
    reader = imageio_ffmpeg.read_frames(str(path))
    w, h = next(reader)["size"]
    frames = [np.frombuffer(f, np.uint8).reshape(h, w, 3) for f in reader]
    if not frames:
        raise EvalInputError(f"no frames in {path}")
    return np.stack(frames)


def through_codec(frames: np.ndarray, fps: float, crf: int) -> np.ndarray:
    """Encode + decode exactly as M6 does, so unlabelled frames carry the same H.264 loss as the MP4s."""
    with tempfile.TemporaryDirectory() as tmp:
        encode_mp4(Path(tmp) / "x.mp4", frames, fps, crf)
        return read_video(Path(tmp) / "x.mp4")


# ---------------------------------------------------------------- faces
# A face is {"bbox": (x0, y0, x1, y1) float array, "emb": embedding}.

def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b) / max(float(np.linalg.norm(a) * np.linalg.norm(b)), 1e-12))


def center(bbox: np.ndarray) -> np.ndarray:
    return np.array([(bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0])


def reference_faces(faces: list[dict], person_alpha: np.ndarray) -> list[dict]:
    """Faces whose bbox center is on the person layer (person_alpha >= 128), with height_px / testable."""
    h, w = person_alpha.shape
    out = []
    for f in faces:
        x, y = np.round(center(f["bbox"])).astype(int)
        if 0 <= x < w and 0 <= y < h and person_alpha[y, x] >= 128:
            height = float(f["bbox"][3] - f["bbox"][1])
            out.append({**f, "height_px": height, "testable": height >= MIN_FACE_PX})
    return out


def project_bbox(bbox: np.ndarray, H: np.ndarray) -> np.ndarray:
    """Axis-aligned bbox of the four corners mapped by H."""
    x0, y0, x1, y1 = bbox
    q = np.array([[x0, y0, 1], [x1, y0, 1], [x0, y1, 1], [x1, y1, 1]], float) @ H.T
    q = q[:, :2] / q[:, 2:]
    return np.concatenate([q.min(axis=0), q.max(axis=0)])


def match_faces(expected: list[np.ndarray], detected: list[np.ndarray],
                radii: list[float]) -> list[int | None]:
    """For each expected bbox the index of its detection, or None.

    One-to-one, nearest centers first; a match needs the centers within radii[i] x the longer side of
    the expected bbox. Position decides, never face similarity, so a changed face cannot be swapped for
    a better-looking one elsewhere in the picture.
    """
    pairs = []
    for i, e in enumerate(expected):
        limit = radii[i] * max(e[2] - e[0], e[3] - e[1])
        for j, d in enumerate(detected):
            dist = float(np.linalg.norm(center(e) - center(d)))
            if dist <= limit:
                pairs.append((dist, i, j))
    out: list[int | None] = [None] * len(expected)
    used: set[int] = set()
    for _, i, j in sorted(pairs):
        if out[i] is None and j not in used:
            out[i] = j
            used.add(j)
    return out


def follow_by_homography(refs: list[dict], frames_faces: list[list[dict]],
                         Hs: np.ndarray) -> list[list[dict | None]]:
    """(b), (c): each frame's faces sit where the person plane homography H_i puts them."""
    out = []
    for faces, H in zip(frames_faces, Hs, strict=True):
        idx = match_faces([project_bbox(r["bbox"], H) for r in refs], [f["bbox"] for f in faces], [0.5] * len(refs))
        out.append([None if j is None else faces[j] for j in idx])
    return out


def follow_by_tracking(refs: list[dict], frames_faces: list[list[dict]]) -> list[list[dict | None]]:
    """(a): no known camera, so follow each face from frame to frame, starting at its place in the photo.

    After missed frames the search radius grows (up to 2x), because the face keeps moving unseen.
    """
    last = [np.asarray(r["bbox"], float) for r in refs]
    misses = [0] * len(refs)
    out = []
    for faces in frames_faces:
        idx = match_faces(last, [f["bbox"] for f in faces], [0.75 * min(1 + 0.25 * m, 2.0) for m in misses])
        row: list[dict | None] = []
        for i, j in enumerate(idx):
            if j is None:
                misses[i] += 1
                row.append(None)
            else:
                misses[i], last[i] = 0, np.asarray(faces[j]["bbox"], float)
                row.append(faces[j])
        out.append(row)
    return out


def face_scores(refs: list[dict], followed: list[list[dict | None]]) -> tuple[dict, list[dict]]:
    """(summary over testable faces, one row per reference face)."""
    rows, sims_all, n_found, n_total = [], [], 0, 0
    for i, r in enumerate(refs):
        hits = [f[i] for f in followed if f[i] is not None]
        sims = [cosine(r["emb"], f["emb"]) for f in hits]
        ok = r["testable"]
        rows.append({"face": i, "ref_face_height_px": round(r["height_px"], 1), "testable": ok,
                     "arcface_mean": float(np.mean(sims)) if ok and sims else None,
                     "arcface_min": float(np.min(sims)) if ok and sims else None,
                     "face_det_rate": len(hits) / len(followed) if ok and followed else None})
        if ok:
            sims_all += sims
            n_found += len(hits)
            n_total += len(followed)
    heights = [r["height_px"] for r in refs if r["testable"]]
    return {"n_ref_faces": len(heights), "n_untestable_faces": len(refs) - len(heights),
            "ref_face_height_px": round(float(np.median(heights)), 1) if heights else None,
            "arcface_mean": float(np.mean(sims_all)) if sims_all else None,
            "arcface_min": float(np.min(sims_all)) if sims_all else None,
            "face_det_rate": n_found / n_total if n_total else None}, rows


class FaceModel:
    """insightface detection + ArcFace embedding. The weights are for non-commercial research only."""

    def __init__(self):
        from insightface.app import FaceAnalysis
        self.app = FaceAnalysis(name=FACE_MODEL, allowed_modules=["detection", "recognition"],
                                providers=["CPUExecutionProvider"])
        self.app.prepare(ctx_id=-1, det_size=DET_SIZE)

    def __call__(self, img: np.ndarray) -> list[dict]:
        return [{"bbox": np.asarray(f.bbox, float), "emb": np.asarray(f.embedding, float)}
                for f in self.app.get(np.ascontiguousarray(img[:, :, ::-1]))]  # insightface wants BGR


# ---------------------------------------------------------------- person-region change

def person_region_mae(frames: np.ndarray, restored: np.ndarray, alpha: np.ndarray, Hs: np.ndarray,
                      erode_px: int) -> float | None:
    """docs/spec.md section 7, criterion 3: mean |frame - warp(restored, H_i)| in the eroded person core.

    Mean over frames, 0-255 units. None if there is no person. Forward warp only, same resampling as M6.
    """
    if not (alpha >= 128).any():
        return None
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * erode_px + 1, 2 * erode_px + 1))
    values = []
    for frame, H in zip(frames, Hs, strict=True):
        person, a = warp_person(restored, alpha, H)
        core = cv2.erode((a >= 250).astype(np.uint8), kernel).astype(bool)
        if core.any():
            values.append(np.abs(frame[core].astype(np.float32) - person[core].astype(np.float32)).mean())
    return float(np.mean(values)) if values else None


# ---------------------------------------------------------------- RAFT warping error

def raft_size(w: int, h: int, long_side: int) -> tuple[int, int]:
    """(w, h) with the given long side, multiples of 8, at least 128 (RAFT's minimum)."""
    s = long_side / max(w, h)
    return max(128, round(w * s / 8) * 8), max(128, round(h * s / 8) * 8)


def warp_by_flow(img: np.ndarray, flow: np.ndarray) -> np.ndarray:
    """img sampled at x + flow(x)."""
    h, w = flow.shape[:2]
    xx, yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(img, xx + flow[..., 0].astype(np.float32), yy + flow[..., 1].astype(np.float32),
                     cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def flow_valid_mask(fw: np.ndarray, bw: np.ndarray) -> np.ndarray:
    """Pixels that stay in the image and pass the forward-backward check (Sundaram et al. 2010)."""
    h, w = fw.shape[:2]
    xx, yy = np.meshgrid(np.arange(w), np.arange(h))
    x, y = xx + fw[..., 0], yy + fw[..., 1]
    inside = (x >= 0) & (x <= w - 1) & (y >= 0) & (y <= h - 1)
    back = warp_by_flow(bw.astype(np.float32), fw)
    diff = ((fw + back) ** 2).sum(-1)
    return inside & (diff < 0.01 * ((fw ** 2).sum(-1) + (back ** 2).sum(-1)) + 0.5)


def warping_error(frames: np.ndarray, flow_fn, long_side: int) -> dict:
    """Warping error at a common size. flow_fn(a, b) -> flow a->b, float (H, W, 2).

    mean_flow_px is reported with it: a still video has error 0 without being any better.
    """
    h, w = frames.shape[1:3]
    size = raft_size(w, h, long_side)
    small = [cv2.resize(f, size, interpolation=cv2.INTER_AREA) for f in frames]
    errs, mags, valid = [], [], []
    for a, b in zip(small[:-1], small[1:]):
        fw, bw = flow_fn(a, b), flow_fn(b, a)
        ok = flow_valid_mask(fw, bw)
        mags.append(float(np.linalg.norm(fw, axis=-1).mean()))
        valid.append(float(ok.mean()))
        if ok.any():
            errs.append(float(np.abs(a.astype(np.float32) - warp_by_flow(b.astype(np.float32), fw))[ok].mean()))
    return {"raft_warp_err": float(np.mean(errs)) if errs else None,
            "mean_flow_px": float(np.mean(mags)) if mags else None,
            "raft_valid_frac": float(np.mean(valid)) if valid else None}


class RaftModel:
    def __init__(self, size: str):
        import torch
        from torchvision.models import optical_flow as of
        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        weights = (of.Raft_Large_Weights if size == "large" else of.Raft_Small_Weights).DEFAULT
        self.name = str(weights)
        self.transform = weights.transforms()
        self.model = (of.raft_large if size == "large" else of.raft_small)(weights=weights).to(self.device).eval()

    def __call__(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        t = self.torch
        x, y = (t.from_numpy(f.copy()).permute(2, 0, 1)[None] for f in (a, b))
        x, y = self.transform(x, y)
        with t.no_grad():
            flow = self.model(x.to(self.device), y.to(self.device))[-1]
        return flow[0].permute(1, 2, 0).float().cpu().numpy()


# ---------------------------------------------------------------- comparison picture

def square_crop(img: np.ndarray, bbox: np.ndarray, out_px: int, scale: float = 1.8) -> np.ndarray:
    half = max(8.0, scale * max(bbox[2] - bbox[0], bbox[3] - bbox[1]) / 2)
    cx, cy = center(bbox)
    M = np.array([[2 * half / out_px, 0, cx - half], [0, 2 * half / out_px, cy - half]])
    return cv2.warpAffine(img, M, (out_px, out_px), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=(32, 32, 32))


def comparison(panels: list[tuple[str, np.ndarray | None, np.ndarray | None]], width: int = 480) -> np.ndarray:
    """One column per (title, frame or None, crop bbox or None): whole frame on top, zoomed crop below."""
    h0, w0 = next(f for _, f, _ in panels if f is not None).shape[:2]
    top_h = round(width * h0 / w0)
    cols = []
    for title, frame, bbox in panels:
        col = np.full((32 + top_h + width, width, 3), 32, np.uint8)
        if frame is None:
            title += ": not run"
        else:
            col[32:32 + top_h] = cv2.resize(frame, (width, top_h), interpolation=cv2.INTER_AREA)
            if bbox is not None:
                col[32 + top_h:] = square_crop(frame, bbox, width)
        cv2.putText(col, title, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        cols.append(col)
    return np.hstack(cols)


# ---------------------------------------------------------------- one photo

def find_versions(photo: Path, svd_dir: Path) -> dict[str, tuple[Path | None, str]]:
    """version -> (video path or None, reason it was not run)."""
    paths = {"svd": svd_dir / f"{photo.name}.mp4", "25d": photo / "out_25d.mp4", "dynamic": photo / "out_dynamic.mp4"}
    out = {v: ((p, "") if p.is_file() else (None, f"missing {p.name}")) for v, p in paths.items()}
    if out["svd"][0] is None:
        out["svd"] = (None, "SVD video missing (T-17)")
    if out["dynamic"][0] is not None and not (photo / "bg_frames").is_dir():
        out["dynamic"] = (None, "missing bg_frames/")
    return out


def evaluate_photo(pid: str, svd_dir: Path, face_model, flow_fn, long_side: int) -> tuple[list, list, np.ndarray]:
    """Returns (result rows, per-face rows, comparison picture)."""
    photo = PHOTOS / pid
    cfg = load_config(SAMPLES / pid / "config.yaml")
    erode_px = cfg["eval"]["core_erode_px"]
    restored, alpha = load_rgb(photo / "restored.png"), load_gray(photo / "person_alpha.png")
    Hs = person_homographies(photo, cfg)
    refs = reference_faces(face_model(restored), alpha) if face_model else []

    # The comparison zooms on the largest reference face, else on the person, else nothing.
    focus, crop = None, None
    if refs:
        focus = int(np.argmax([r["height_px"] for r in refs]))
        crop = refs[focus]["bbox"]
    elif (alpha >= 128).any():  # the largest person blob, not the union of people all over the picture
        _, _, stats, _ = cv2.connectedComponentsWithStats((alpha >= 128).astype(np.uint8))
        x, y, w, h = stats[1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA])), :4]
        crop = np.array([x, y, x + w, y + h], float)

    rows, face_rows, panels = [], [], [("input", restored, crop)]
    for version, (path, why) in find_versions(photo, svd_dir).items():
        row = {"photo": pid, "version": version, "status": "ok", "note": why}
        if path is None:
            rows.append({**row, "status": "not run"})
            panels.append((TITLES[version], None, None))
            continue
        video = read_video(path)
        if video.shape[1:] != restored.shape:
            raise EvalInputError(f"{pid}: {path.name} is {video.shape[2]}x{video.shape[1]}, restored.png is "
                                 f"{restored.shape[1]}x{restored.shape[0]}; re-run this photo")
        row["n_frames"] = len(video)
        notes, shown, box = [], video[-1], crop
        if version == "svd":
            notes.append("person-region MAE N/A (no camera pose)")
        else:
            if len(video) != len(Hs):
                raise EvalInputError(f"{pid}: {path.name} has {len(video)} frames, config has {len(Hs)}; re-run M6")
            frames = render_frames(photo, {**cfg, "mode": version})
            row["person_mae_pre"] = person_region_mae(frames, restored, alpha, Hs, erode_px)
            if version == "dynamic":
                # The burned-in AI label covers pixels (sometimes the person) and looks like a still region to
                # RAFT: measure the same frames without it, after the same codec. The picture keeps the label.
                video = through_codec(frames, cfg["fps"], cfg["m6"]["crf"])
                notes.append("measured on unlabelled re-encoded frames")
            row["person_mae_decoded"] = person_region_mae(video, restored, alpha, Hs, erode_px)
            if (row["person_mae_decoded"] or 0) >= cfg["eval"]["person_diff_threshold"]:
                notes.append("decoded person MAE above the criterion-3 threshold: H.264 loss, or an MP4 older than "
                             "its inputs")
            if crop is not None:
                box = project_bbox(crop, Hs[-1])

        if face_model:
            followed = []
            if refs:
                found = [face_model(f) for f in video]
                followed = follow_by_tracking(refs, found) if version == "svd" else \
                    follow_by_homography(refs, found, Hs)
            scores, per_face = face_scores(refs, followed)
            row.update(scores)
            face_rows += [{"photo": pid, "version": version, **r} for r in per_face]
            if version == "svd" and refs:
                hits = [f[focus]["bbox"] for f in followed if f[focus] is not None]
                box = hits[-1] if hits else crop
        if flow_fn:
            row.update(warping_error(video, flow_fn, long_side))
        row["note"] = "; ".join(notes)
        rows.append(row)
        panels.append((TITLES[version], shown, box))
    return rows, face_rows, comparison(panels)


# ---------------------------------------------------------------- report

def aggregate(rows: list[dict], photos: list[str], version: str) -> dict:
    ok = [r for r in rows if r["version"] == version and r["photo"] in photos and r["status"] == "ok"]

    def col(key):
        return [r[key] for r in ok if is_number(r.get(key))]
    out = {"n": len(ok), "n_face_photos": len(col("arcface_mean")),
           "arcface_min": min(col("arcface_min")) if col("arcface_min") else None}
    for key in ("arcface_mean", "face_det_rate", "person_mae_pre", "person_mae_decoded", "raft_warp_err",
                "mean_flow_px", "raft_valid_frac"):
        out[key] = float(np.mean(col(key))) if col(key) else None
    return out


def summary_table(rows: list[dict], photos: list[str], versions: tuple[str, ...]) -> str:
    header = ["version", "photos", "photos with faces", "ArcFace mean ↑", "ArcFace min ↑", "face det. rate ↑",
              "person MAE pre-encode ↓", "person MAE decoded ↓", "RAFT warp err ↓", "mean flow (px)", "valid flow"]
    body = []
    for v in versions:
        a = aggregate(rows, photos, v)
        if a["n"] == 0:
            body.append([TITLES[v], "not run"] + ["–"] * (len(header) - 2))
            continue
        mae = ["N/A (no camera pose)"] * 2 if v == "svd" else [fmt(a["person_mae_pre"]), fmt(a["person_mae_decoded"])]
        body.append([TITLES[v], str(a["n"]), str(a["n_face_photos"]), fmt(a["arcface_mean"]), fmt(a["arcface_min"]),
                     fmt(a["face_det_rate"]), *mae, fmt(a["raft_warp_err"]), fmt(a["mean_flow_px"]),
                     fmt(a["raft_valid_frac"])])
    return markdown_table(header, body)


def matched_photos(rows: list[dict], photos: list[str], versions: tuple[str, ...]) -> list[str]:
    """Photos that have every version that was run at all, so the rows of a table cover the same photos."""
    ok = [{r["photo"] for r in rows if r["version"] == v and r["status"] == "ok"} & set(photos) for v in versions]
    ok = [s for s in ok if s]
    common = set.intersection(*ok) if ok else set()
    return [p for p in photos if p in common]


def build_summary(rows: list[dict], photos: list[str], long_side: int, mismatch: list[str]) -> str:
    full = matched_photos(rows, photos, ("svd", "25d"))
    dyn = matched_photos(rows, [p for p in DYNAMIC_SUBSET if p in photos], VERSIONS)
    parts = ["# Experiment 1: three versions", ""]
    if mismatch:
        parts += [f"> **NOT REPORTABLE**: photos/ made with the wrong M2 model for {', '.join(mismatch)} "
                  "(--allow-m2-mismatch).", ""]
    parts += [f"## Full set: (a) vs (b), n = {len(full)}", "", "Photos: " + (", ".join(full) or "none"), "",
              summary_table(rows, full, ("svd", "25d")), "",
              f"## Dynamic subset: (a) vs (b) vs (c), n = {len(dyn)}", "", "Photos: " + (", ".join(dyn) or "none"), "",
              summary_table(rows, dyn, VERSIONS), "",
              "## Notes", "",
              "- ArcFace mean averages the per-photo means of **detected** faces; read it together with the detection "
              f"rate. Faces under {MIN_FACE_PX} px in the input are excluded (n_untestable_faces in results.csv).",
              "- Faces are matched by position ((b), (c): person homography; (a): frame-to-frame tracking), never by "
              "best similarity.",
              "- Person-region MAE needs the camera pose of every frame. SVD's camera cannot be controlled or read "
              "back, so it is N/A for (a); this is a limitation of the baseline, not a missing run.",
              f"- RAFT: all versions resized to long side {long_side} px; error over pixels that pass the "
              "forward-backward check, 0-255 units. Read it with mean flow: a still video scores 0.",
              "- (c) is measured on the same frames without the burned-in AI label (re-encoded with the same H.264 "
              "settings), because the label would count as a person change and as a still region.", ""]
    return "\n".join(parts)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_photo_args(p)
    p.add_argument("--svd-dir", type=Path, default=SVD_DIR)
    p.add_argument("--raft-model", choices=["large", "small"], default="large")
    p.add_argument("--raft-long-side", type=int, default=576)
    p.add_argument("--skip-faces", action="store_true", help="no ArcFace (smoke test)")
    p.add_argument("--skip-raft", action="store_true", help="no RAFT (smoke test)")
    p.add_argument("--output", type=Path, default=EVAL_OUT / "exp1")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    t0 = time.time()
    ids = resolve_photo_ids(args.photos, args.all)
    audits = {}
    try:
        for pid in ids:
            validate_public_sample(SAMPLES / pid)
            audits[pid] = check_photo_m2_model(SAMPLES / pid, PHOTOS / pid, args.allow_m2_mismatch)
    except (InputError, EvalInputError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    rows, face_rows = [], []
    raft, raft_name = None, None
    try:
        face_model = None if args.skip_faces else FaceModel()
        if not args.skip_raft:
            raft = RaftModel(args.raft_model)
            raft_name = raft.name
        for pid in ids:
            print(f"[{pid}] ...", flush=True)
            r, f, picture = evaluate_photo(pid, args.svd_dir, face_model, raft, args.raft_long_side)
            rows += r
            face_rows += f
            save_rgb(args.output / "comparisons" / f"{pid}.png", picture)
            write_csv(args.output / "results.csv", rows, FIELDS)
            write_csv(args.output / "faces.csv", face_rows, FACE_FIELDS)
    except (EvalInputError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    finally:
        raft = None
        release_gpu()
    mismatch = [p for p, a in audits.items() if not a["match"]]
    (args.output / "summary.md").write_text(build_summary(rows, ids, args.raft_long_side, mismatch), encoding="utf-8")
    write_json(args.output / "run_meta.json", {
        "timestamp": now_iso(), "seconds": round(time.time() - t0, 1), **gpu_info(), "photos": audits,
        "face_model": None if args.skip_faces else f"insightface {FACE_MODEL}, det_size {DET_SIZE}, CPU",
        "min_face_px": MIN_FACE_PX, "raft": raft_name, "raft_long_side": args.raft_long_side,
        "measured_frames": {"svd": "decoded MP4", "25d": "decoded MP4",
                       "dynamic": "render_frames() without the AI label, re-encoded with the same crf"},
        "versions": pkg_versions("torch", "torchvision", "insightface", "onnxruntime", "opencv-python-headless")})
    print(args.output / "summary.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
