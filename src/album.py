"""Build the standalone reminiscence album from samples and processed photos."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(__file__).with_name("album_assets")
DEFAULT_QUESTIONS = (
    "如果走進這張照片，您覺得會聽到什麼聲音、聞到什麼味道？",
    "以前在您住的地方，大家也是這樣去市場、搭車嗎？",
    "看到這一幕，有沒有想到以前一件印象深刻的小事？想聊哪一段都可以。",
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


def _read_metadata(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read metadata from {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def build_album(samples: Path, photos: Path, output: Path, *, preview: bool = False) -> int:
    """Write a `file://` bundle. Preview mode can also show photos awaiting processing."""
    cards = []
    copies = []
    for sample in sorted(samples.iterdir()):
        if not sample.is_dir() or sample.name.startswith((".", "_")):
            continue
        processed = photos / sample.name
        videos = {
            mode: processed / f"out_{mode}.mp4"
            for mode in ("25d", "dynamic")
            if (processed / f"out_{mode}.mp4").is_file()
        }
        if not preview and not videos and not (processed / "restored.png").is_file():
            continue

        original = sample / "original.png"
        if not original.is_file():
            raise ValueError(f"Missing original photo: {original}")
        source = _read_metadata(sample / "source.json")
        optional = sample / "album.json"
        album = _read_metadata(optional) if optional.is_file() else {}
        questions = album.get("questions", DEFAULT_QUESTIONS)
        if (
            not isinstance(questions, (list, tuple))
            or len(questions) not in (2, 3)
            or not all(isinstance(question, str) and question.strip() for question in questions)
        ):
            raise ValueError(f"{optional}: questions must contain two or three non-empty strings")

        media = f"media/{quote(sample.name, safe='')}"
        card = {
            "title": source["title"],
            "year": source["year"],
            "author": source["author"],
            "license": source["license"],
            "url": source["url"],
            "place": album.get("place"),
            "caption": album.get("caption"),
            "questions": questions,
            "holding": HOLDINGS.get(source["url"]),
            "image": f"{media}/original.png",
            "videos": {mode: f"{media}/{path.name}" for mode, path in videos.items()},
        }
        cards.append(card)
        media_dir = output / "media" / sample.name
        copies.extend((path, media_dir / path.name) for path in (original, *videos.values()))

    if not cards:
        return 0
    output.mkdir(parents=True, exist_ok=True)
    for source_path, target in copies:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, target)
    for name in ("index.html", "style.css", "album.js"):
        shutil.copyfile(TEMPLATE / name, output / name)
    payload = json.dumps(cards, ensure_ascii=False, indent=2)
    (output / "data.js").write_text(f"window.ALBUM = {payload};\n", encoding="utf-8")
    return len(cards)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="include unprocessed photos in a separate album")
    args = parser.parse_args()
    output = ROOT / "outputs" / ("album-preview" if args.preview else "album")
    try:
        count = build_album(ROOT / "samples", ROOT / "photos", output, preview=args.preview)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"error: {exc}\n")
    if not count:
        parser.exit(1, "No processed photos. Run the pipeline first or use --preview to browse the stills.\n")
    print(f"{count} photos: {output / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
