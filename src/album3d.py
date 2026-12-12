"""Build the interactive 3D reminiscence album (docs/spec.md 5.7): outputs/album-3d/, opens from file://.

    uv run python -m src.album3d                  # the 8 USR photos
    uv run python -m src.album3d --all            # every sample with M1-M4 outputs
    uv run python -m src.album3d golden taroko-gorge --output outputs/album-3d-test
    uv run python -m src.album3d --cards          # rewrite data.js and the page only, keep the 3D scenes

Content rules (docs/spec.md 5.7): archive facts from source.json + album.json (English: album.en.json),
default questions, plus
a real-time view per photo: the browser renders the M2-M4 layers with WebGL 2. The person layer is
restored.png + person_alpha.png, pixels unchanged; the browser only applies the plane homography (a
textured quad at the M6 person depth).

Written to the output folder (other files there are left alone):
  stills/<id>.jpg   original.png, long side <= 1536 px
  scenes/<id>.js    window.ALBUM3D_SCENES[id] = {...}, 3D layers as base64, loaded when the photo is opened
  data.js           window.ALBUM3D = [...], the photos of this build, in order; each record carries the
                    Traditional Chinese content at top level and the English content under "en"
  index.html, album3d.css, album3d.js, i18n.js (UI strings, zh-Hant + en), fonts/ (src/album3d_assets/)
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import shutil
from pathlib import Path
from urllib.parse import quote

import cv2
import numpy as np
from PIL import Image

from src.common.config import load_config
from src.common.io import load_gray, load_npy, load_rgb
from src.m6_camera import load_K, reference_depth

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).with_name("album3d_assets")

# Used when album.json has no "questions" (docs/spec.md 5.7).
DEFAULT_QUESTIONS = (
    "如果走進這張照片，您覺得會聽到什麼聲音、聞到什麼味道？",
    "以前在您住的地方，大家也是這樣去市場、搭車嗎？",
    "看到這一幕，有沒有想到以前一件印象深刻的小事？想聊哪一段都可以。",
)
# Used when album.en.json has no "questions": the same three levels in English (T-23).
DEFAULT_QUESTIONS_EN = (
    "If you walked into this photo, what sounds do you think you would hear, and what might you smell?",
    "Where you lived back then, did people also go to the market or travel like this?",
    "Does this scene bring back a small moment that stayed with you? We can talk about any part you like.",
)

# Key the catalog records by source URL so a replacement sample cannot inherit the old holding.
HOLDINGS = {
    "https://commons.wikimedia.org/wiki/File:At_the_entrance_of_a_market_in_Taihoku_circa_1940.jpg": {
        "name": "國家攝影文化中心（典藏輸出件）",
        "url": "https://collections.culture.tw/ncop_collectionsweb/Collection?GID=MIM8MDMFMKMAMRMLME",
    },
    "https://commons.wikimedia.org/wiki/File:School_for_Aboriginal_Children_in_Nanō,_Formosa_under_Japanese_rule.jpg": {
        "name": "國立臺灣歷史博物館（出版物典藏）",
        "url": "https://collections.nmth.gov.tw/CollectionContent.aspx?a=132&rno=2004.020.0109.0037",
    },
}
# English names of the same holdings, keyed the same way; the catalog page URL stays the one in HOLDINGS.
HOLDINGS_EN = {
    "https://commons.wikimedia.org/wiki/File:At_the_entrance_of_a_market_in_Taihoku_circa_1940.jpg":
        "National Center of Photography and Images (archival print)",
    "https://commons.wikimedia.org/wiki/File:School_for_Aboriginal_Children_in_Nanō,_Formosa_under_Japanese_rule.jpg":
        "National Museum of Taiwan History (published collection)",
}

# The 8 USR entry photos, in album order.
DEFAULT_PHOTOS = ["golden", "kensei-bike", "kensei-veranda", "taihei-restaurant", "river-fishermen",
                  "taroko-gorge", "market-entrance", "taroko-field-trip"]
DEFAULT_RANGE = 0.5
# Less movement where stretching at depth breaks is obvious at 0.5 (checked by eye at the corners).
RANGE_OVERRIDE = {"river-fishermen": 0.35, "taihei-restaurant": 0.35, "taroko-gorge": 0.35}

# Same rules as run.py (docs/interfaces.md); tests/test_album3d.py keeps the two in step.
SOURCE_KEYS = ["title", "url", "author", "year", "license", "retrieved"]
ALLOWED_LICENSES = {"Public domain", "CC0", "CC BY"}
LAYERS = ["restored.png", "depth.npy", "K.json", "person_alpha.png", "bg_rgb.png", "bg_depth.npy"]

STILL_MAX_SIDE = 1536
MESH_STRIDE = 2


# ---------------------------------------------------------------- facts

def _read_object(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def read_source(sample: Path) -> dict:
    """source.json of a sample; ValueError unless every key is filled and the license is allowed."""
    source = _read_object(sample / "source.json")

    def filled(key: str) -> bool:
        value = source.get(key)
        if key == "year" and isinstance(value, int) and not isinstance(value, bool):
            return True
        return isinstance(value, str) and bool(value.strip())
    missing = [k for k in SOURCE_KEYS if not filled(k)]
    if missing:
        raise ValueError(f"{sample.name}: source.json needs non-empty text for {', '.join(missing)}")
    if source["license"] not in ALLOWED_LICENSES:
        raise ValueError(f"{sample.name}: license {source['license']!r} not allowed; "
                         f"use one of {', '.join(sorted(ALLOWED_LICENSES))}")
    return source


def read_album(path: Path, default_questions: tuple[str, ...]) -> tuple[dict, list[str]]:
    """(album.json or album.en.json object, its questions); {} and the defaults when the file is absent.

    ValueError unless "place" / "caption" are absent, null or non-empty text, and "questions" (if given)
    holds two or three non-empty strings."""
    album = _read_object(path) if path.is_file() else {}
    for key in ("place", "caption"):
        value = album.get(key)
        if value is not None and not (isinstance(value, str) and value.strip()):
            raise ValueError(f"{path}: {key} must be non-empty text or null")
    questions = album.get("questions", default_questions)
    if (not isinstance(questions, (list, tuple)) or len(questions) not in (2, 3)
            or not all(isinstance(q, str) and q.strip() for q in questions)):
        raise ValueError(f"{path}: questions must contain two or three non-empty strings")
    return album, list(questions)


def card(sample: Path) -> dict:
    """data.js record of one photo, without "aspect" (known once the still exists).

    Top-level text is Traditional Chinese; "en" holds the English content. The viewer falls back field by
    field to the Chinese place / caption when "en" lacks one (docs/decisions.md, T-23)."""
    source = read_source(sample)
    album, questions = read_album(sample / "album.json", DEFAULT_QUESTIONS)
    album_en, questions_en = read_album(sample / "album.en.json", DEFAULT_QUESTIONS_EN)
    holding = HOLDINGS.get(source["url"])
    name = quote(sample.name, safe="")
    return {"id": sample.name, "title": source["title"], "year": source["year"], "author": source["author"],
            "license": source["license"], "url": source["url"], "place": album.get("place"),
            "caption": album.get("caption"), "questions": questions,
            "holding": holding,
            "en": {"place": album_en.get("place"), "caption": album_en.get("caption"), "questions": questions_en,
                   "holding": ({"name": HOLDINGS_EN[source["url"]], "url": holding["url"]}
                               if holding and source["url"] in HOLDINGS_EN else None)},
            "still": f"stills/{name}.jpg",
            "scene": f"scenes/{name}.js", "range": RANGE_OVERRIDE.get(sample.name, DEFAULT_RANGE),
            # for the AI transparency view: the browser repeats M4's dilation of the person mask
            "dilate_px": int(load_config(sample / "config.yaml")["m4"]["dilate_px"])}


# ---------------------------------------------------------------- 3D layers

def data_uri(img: Image.Image, fmt: str, **kw) -> str:
    buf = io.BytesIO()
    img.save(buf, fmt, **kw)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def pack_inverse_depth(bg_depth: np.ndarray) -> tuple[np.ndarray, float, float]:
    """(uint8 (H, W, 3), near_m, far_m): inverse depth as 16 bits, high byte in R, low byte in G.

    Viewer-only clean-up: the median removes speckle, the bilateral filter smooths surfaces and keeps
    depth breaks. album3d.js decodes 1/z = 1/far + q (1/near - 1/far) with q = (256 R + G) / 65535.
    """
    inv = cv2.medianBlur((1.0 / bg_depth.astype(np.float64)).astype(np.float32), 5)
    span = float(inv.max() - inv.min())
    if span > 1e-9:
        inv = cv2.bilateralFilter(inv, 9, 0.03 * span, 4)
    inv = inv.astype(np.float64)
    lo, hi = float(inv.min()), float(inv.max())
    packed = np.zeros((*inv.shape, 3), np.uint8)
    if hi - lo >= 1e-9:  # flat depth: q = 0 everywhere, which decodes to far_m
        q = np.round((inv - lo) / (hi - lo) * 65535).astype(np.uint16)
        packed[..., 0], packed[..., 1] = q >> 8, q & 255
    return packed, 1.0 / hi, 1.0 / lo


def person_layer(restored: np.ndarray, alpha: np.ndarray) -> tuple[np.ndarray, dict] | None:
    """(RGBA crop, bbox) or None. "No person" = no pixel >= 128 (docs/interfaces.md); the crop itself
    takes in every pixel with alpha > 0, so the feathered edge is not cut off."""
    if not (alpha >= 128).any():
        return None
    ys, xs = np.nonzero(alpha)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    return np.dstack([restored, alpha])[y0:y1, x0:x1], {"x0": x0, "y0": y0, "x1": x1, "y1": y1}


def scene(photo_id: str, sample: Path, photo: Path) -> dict:
    cam = load_config(sample / "config.yaml")["camera"]
    restored, alpha = load_rgb(photo / "restored.png"), load_gray(photo / "person_alpha.png")
    bg_rgb, depth = load_rgb(photo / "bg_rgb.png"), load_npy(photo / "depth.npy")
    K = load_K(photo)
    h, w = restored.shape[:2]
    packed, near, far = pack_inverse_depth(load_npy(photo / "bg_depth.npy"))
    if packed.shape[:2] != (h, w) or alpha.shape != (h, w) or depth.shape != (h, w) or bg_rgb.shape[:2] != (h, w):
        raise ValueError(f"{photo_id}: layers differ in size; run the pipeline again for this photo")
    person = person_layer(restored, alpha)
    return {
        "meta": {"photo": photo_id, "width": w, "height": h,
                 "K": {"fx": float(K[0, 0]), "fy": float(K[1, 1]), "cx": float(K[0, 2]), "cy": float(K[1, 2])},
                 "zoom_factor": cam["zoom_factor"],
                 "person_depth_m": reference_depth(depth, alpha),
                 "person_bbox": person[1] if person else None,
                 "depth_packing": {"kind": "inverse16_rg", "near_m": near, "far_m": far},
                 "max_translation_ratio": cam["max_translation_ratio"], "max_angle_rad": cam["max_angle_rad"],
                 "mesh_stride": MESH_STRIDE},
        "bg": data_uri(Image.fromarray(bg_rgb), "JPEG", quality=90),
        "depth": data_uri(Image.fromarray(packed), "PNG"),
        "person": data_uri(Image.fromarray(person[0]), "PNG") if person else None,
    }


# ---------------------------------------------------------------- build

def is_processed(photo: Path) -> bool:
    return all((photo / name).is_file() for name in LAYERS)


def processed_samples(samples: Path, photos: Path) -> list[str]:
    """Every sample with M1-M4 outputs: the USR photos in album order, then the rest by name."""
    ids = [p.name for p in sorted(samples.iterdir())
           if p.is_dir() and not p.name.startswith((".", "_")) and is_processed(photos / p.name)]
    return [p for p in DEFAULT_PHOTOS if p in ids] + [p for p in ids if p not in DEFAULT_PHOTOS]


def build_album3d(ids: list[str], samples: Path, photos: Path, output: Path, *, cards_only: bool = False) -> int:
    """Write the bundle for these photos. Returns how many. ValueError before anything is written."""
    ids = list(dict.fromkeys(ids))
    cards = []
    for pid in ids:
        sample = samples / pid
        if not sample.is_dir():
            raise ValueError(f"no sample folder {sample}")
        record = card(sample)
        if cards_only:
            needed = [output / "stills" / f"{pid}.jpg", output / "scenes" / f"{pid}.js"]
        else:
            needed = [sample / "original.png", *(photos / pid / name for name in LAYERS)]
        missing = [str(p) for p in needed if not p.is_file()]
        if missing:
            hint = "build without --cards" if cards_only else f"uv run python run.py --photo {pid}"
            raise ValueError(f"{pid}: missing {', '.join(missing)} ({hint} first)")
        cards.append(record)
    if not cards:
        return 0

    (output / "stills").mkdir(parents=True, exist_ok=True)
    (output / "scenes").mkdir(exist_ok=True)
    for record in cards:
        pid = record["id"]
        still_path = output / "stills" / f"{pid}.jpg"
        if cards_only:
            h, w = load_rgb(still_path).shape[:2]
        else:
            still = Image.fromarray(load_rgb(samples / pid / "original.png"))
            still.thumbnail((STILL_MAX_SIDE, STILL_MAX_SIDE), Image.Resampling.LANCZOS)
            still.save(still_path, quality=88)
            w, h = still.size
            payload = json.dumps(scene(pid, samples / pid, photos / pid), ensure_ascii=False)
            (output / "scenes" / f"{pid}.js").write_text(
                f"(window.ALBUM3D_SCENES = window.ALBUM3D_SCENES || {{}})[{json.dumps(pid)}] = {payload};\n",
                encoding="utf-8")
            print(pid, flush=True)
        record["aspect"] = round(w / h, 4)
    for path in (ASSETS / n for n in ("index.html", "album3d.css", "album3d.js", "i18n.js")):
        shutil.copyfile(path, output / path.name)
    if (ASSETS / "fonts").is_dir():
        shutil.copytree(ASSETS / "fonts", output / "fonts", dirs_exist_ok=True)
    (output / "data.js").write_text("window.ALBUM3D = " + json.dumps(cards, ensure_ascii=False, indent=1) + ";\n",
                                    encoding="utf-8")
    return len(cards)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("photos", nargs="*", metavar="photo_id", help="default: the 8 USR photos")
    parser.add_argument("--all", action="store_true", help="every sample with M1-M4 outputs")
    parser.add_argument("--cards", action="store_true", help="rewrite data.js and the page only, keep the 3D scenes")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "album-3d")
    args = parser.parse_args(argv)
    if args.all and args.photos:
        parser.error("give photo ids or --all, not both")
    samples, photos = ROOT / "samples", ROOT / "photos"
    ids = processed_samples(samples, photos) if args.all else args.photos or DEFAULT_PHOTOS
    try:
        count = build_album3d(ids, samples, photos, args.output, cards_only=args.cards)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"error: {exc}\n")
    if not count:
        parser.exit(1, "No processed photos. Run the pipeline first.\n")
    print(f"{count} photos: {args.output / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
