import json
from pathlib import Path

from src.album import DEFAULT_QUESTIONS, HOLDINGS, build_album


def write_sample(samples: Path, sample_id: str, *, url: str, album: dict | None = None) -> Path:
    folder = samples / sample_id
    folder.mkdir(parents=True)
    (folder / "original.png").write_bytes(b"archive photo")
    source = {
        "title": "Taipei street & market",
        "year": 1940,
        "url": url,
        "author": "Photographer name",
        "license": "Public domain",
    }
    (folder / "source.json").write_text(json.dumps(source), encoding="utf-8")
    if album is not None:
        (folder / "album.json").write_text(json.dumps(album), encoding="utf-8")
    return folder


def read_cards(output: Path) -> list[dict]:
    data = (output / "data.js").read_text(encoding="utf-8")
    assert data.startswith("window.ALBUM = ") and data.rstrip().endswith(";")
    return json.loads(data.removeprefix("window.ALBUM = ").rstrip().removesuffix(";"))


def test_build_album_uses_source_facts_and_copies_processed_media(tmp_path):
    samples, photos, output = [tmp_path / name for name in ("samples", "photos", "album")]
    known_url = next(iter(HOLDINGS))
    archived = write_sample(samples, "market scene", url=known_url, album={
        "place": "永樂町",
        "caption": "來源說明",
        "questions": ["可能聽到什麼？", "您記得以前的市場是什麼樣子嗎？"],
    })
    write_sample(samples, "still", url="https://example.org/still")
    write_sample(samples, "unprocessed", url="https://example.org/unprocessed")

    rendered = photos / archived.name
    rendered.mkdir(parents=True)
    (rendered / "restored.png").write_bytes(b"processed photo")
    for mode in ("25d", "dynamic"):
        (rendered / f"out_{mode}.mp4").write_bytes(f"{mode} video with original encoding".encode())
    (photos / "still").mkdir()
    (photos / "still" / "restored.png").touch()

    assert build_album(samples, photos, output) == 2
    card, still = read_cards(output)
    assert card["title"] == "Taipei street & market"
    assert card["year"] == 1940
    assert card["holding"] == HOLDINGS[known_url]
    assert card["image"] == "media/market%20scene/original.png"
    assert card["caption"] == "來源說明"
    assert card["questions"] == ["可能聽到什麼？", "您記得以前的市場是什麼樣子嗎？"]
    assert still["holding"] is None and still["videos"] == {}
    assert still["questions"] == list(DEFAULT_QUESTIONS)
    for filename in ("original.png", "out_25d.mp4", "out_dynamic.mp4"):
        source = archived if filename == "original.png" else rendered
        assert (output / "media" / archived.name / filename).read_bytes() == (source / filename).read_bytes()

    assert 'src="data.js"' in (output / "index.html").read_text(encoding="utf-8")
    assert (output / "style.css").is_file() and (output / "album.js").is_file()
    assert not (output / "media" / "unprocessed").exists()


def test_preview_includes_samples_before_batch_render(tmp_path):
    samples, photos, output = [tmp_path / name for name in ("samples", "photos", "album")]
    write_sample(samples, "new", url="https://example.org/new")
    assert build_album(samples, photos, output) == 0
    assert not output.exists()
    assert build_album(samples, photos, output, preview=True) == 1
    assert read_cards(output)[0]["videos"] == {}
