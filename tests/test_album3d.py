import base64
import io
import json
import re
import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image

import run as pipeline
from eval.common import SHOWCASE
from src import album3d
from src.common.io import load_npy, load_rgb, save_gray, save_npy
from src.common.masks import dilate_person_mask
from tests.conftest import VALID_SOURCE, write_sample
from tests.test_m6 import write_synthetic

H, W = 64, 96


def add_photo(roots, photo_id, *, source=VALID_SOURCE, alpha=None):
    samples, photos = roots
    write_sample(samples, photo_id, size=(100, 150), source=source)
    write_synthetic(photos / photo_id, h=H, w=W)
    if alpha is not None:
        save_gray(photos / photo_id / "person_alpha.png", alpha)


def read_cards(output):
    text = (output / "data.js").read_text(encoding="utf-8")
    assert text.startswith("window.ALBUM3D = ") and text.rstrip().endswith(";")
    return json.loads(text.removeprefix("window.ALBUM3D = ").rstrip().removesuffix(";"))


def read_scene(output, photo_id):
    text = (output / "scenes" / f"{photo_id}.js").read_text(encoding="utf-8")
    head = f'(window.ALBUM3D_SCENES = window.ALBUM3D_SCENES || {{}})["{photo_id}"] = '
    assert text.startswith(head)
    return json.loads(text.removeprefix(head).rstrip().removesuffix(";"))


def decode(uri):
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))))


def unpack(packed, near, far):
    """The decoding in album3d.js."""
    q = (packed[..., 0].astype(float) * 256 + packed[..., 1]) / 65535
    return 1 / (1 / far + q * (1 / near - 1 / far))


# ---------------------------------------------------------------- contract with run.py and eval/

def test_source_validation_constants_match_run_py():
    assert album3d.SOURCE_KEYS == pipeline.SOURCE_KEYS
    assert album3d.ALLOWED_LICENSES == pipeline.ALLOWED_LICENSES
    assert album3d.DEFAULT_PHOTOS == SHOWCASE
    assert set(album3d.RANGE_OVERRIDE) <= set(album3d.DEFAULT_PHOTOS)


@pytest.mark.parametrize("source", [
    {**VALID_SOURCE, "license": "CC BY-SA"}, {**VALID_SOURCE, "license": ["CC0"]}, {**VALID_SOURCE, "title": " "},
    {**VALID_SOURCE, "year": 1940}, {**VALID_SOURCE, "year": True},
    {k: v for k, v in VALID_SOURCE.items() if k != "retrieved"}, VALID_SOURCE])
def test_source_validation_agrees_with_run_py(roots, source):
    sample = write_sample(roots[0], "x", source=source)
    try:
        pipeline.validate_source(sample)
        accepted = True
    except pipeline.InputError:
        accepted = False
    if accepted:
        assert album3d.read_source(sample) == source
    else:
        with pytest.raises(ValueError):
            album3d.read_source(sample)


# ---------------------------------------------------------------- depth packing

def test_pack_inverse_depth_roundtrip():
    inv = np.linspace(1 / 1.5, 1 / 15, 120)[None].repeat(80, 0)
    packed, near, far = album3d.pack_inverse_depth((1 / inv).astype(np.float32))
    assert packed.dtype == np.uint8 and packed.shape == (80, 120, 3) and not packed[..., 2].any()
    assert 1.4 < near < far < 16
    # inside, away from the filters' borders, a ramp survives the clean-up and the 16-bit packing
    np.testing.assert_allclose(1 / unpack(packed, near, far)[10:-10, 10:-10], inv[10:-10, 10:-10], rtol=0.02)


def test_pack_inverse_depth_keeps_a_depth_break():
    depth = np.full((64, 64), 10.0, np.float32)
    depth[:, :32] = 2.0
    z = unpack(*album3d.pack_inverse_depth(depth))
    assert z[32, 25] == pytest.approx(2, rel=1e-3) and z[32, 38] == pytest.approx(10, rel=1e-3)


@pytest.mark.parametrize("depth", [np.full((40, 50), 3.0, np.float32), np.full((40, 50), 3.0, np.float64)])
def test_pack_inverse_depth_flat(depth):
    packed, near, far = album3d.pack_inverse_depth(depth)
    assert np.isfinite([near, far]).all() and not packed.any()
    np.testing.assert_allclose(unpack(packed, near, far), 3.0, rtol=1e-6)


# ---------------------------------------------------------------- bundle

def test_build_subset_and_person_bbox_preserves_feather(roots, tmp_path):
    alpha = np.zeros((H, W), np.uint8)
    alpha[19:41, 29:51] = 3  # feather ring, far below 128
    alpha[20:40, 30:50] = 255
    add_photo(roots, "a", alpha=alpha)
    add_photo(roots, "b")
    add_photo(roots, "unused")
    out = tmp_path / "album-3d"
    (out / "check").mkdir(parents=True)
    (out / "check" / "keep.txt").write_text("x", encoding="utf-8")

    assert album3d.build_album3d(["b", "a"], *roots, out) == 2
    assert sorted(p.name for p in out.iterdir()) == ["album3d.css", "album3d.js", "check", "data.js", "fonts",
                                                     "i18n.js", "index.html", "scenes", "stills"]
    assert (out / "fonts" / "Iansui-Regular.woff2").is_file()
    assert (out / "fonts" / "NotoSerifTC-Regular.woff2").is_file()
    assert (out / "check" / "keep.txt").read_text(encoding="utf-8") == "x"

    cards = read_cards(out)
    assert [c["id"] for c in cards] == ["b", "a"]
    for c in cards:
        assert (out / c["still"]).is_file() and (out / c["scene"]).is_file()
        assert c["license"] == "CC0" and c["questions"] == list(album3d.DEFAULT_QUESTIONS) and c["holding"] is None
        assert c["aspect"] == 1.5 and c["range"] == album3d.DEFAULT_RANGE
        assert c["en"] == {"place": None, "caption": None, "questions": list(album3d.DEFAULT_QUESTIONS_EN),
                           "holding": None}
    assert load_rgb(out / "stills" / "a.jpg")[50, 75, 0] > 150  # RGB, not BGR

    s = read_scene(out, "a")
    meta, photo = s["meta"], roots[1] / "a"
    assert meta["person_bbox"] == {"x0": 29, "y0": 19, "x1": 51, "y1": 41}
    assert (meta["width"], meta["height"]) == (W, H) and meta["K"]["fx"] == 120
    person = decode(s["person"])
    np.testing.assert_array_equal(person[..., 3], alpha[19:41, 29:51])
    np.testing.assert_array_equal(person[..., :3], load_rgb(photo / "restored.png")[19:41, 29:51])  # unchanged pixels
    assert decode(s["bg"]).shape == (H, W, 3)
    z = unpack(decode(s["depth"]), meta["depth_packing"]["near_m"], meta["depth_packing"]["far_m"])
    np.testing.assert_allclose(z, load_npy(photo / "bg_depth.npy"), rtol=1e-3)

    # a smaller build into the same folder lists only its own photos
    assert album3d.build_album3d(["a"], *roots, out) == 1
    assert [c["id"] for c in read_cards(out)] == ["a"]


@pytest.mark.parametrize("value", [0, 127])
def test_no_person_layer_below_the_contract_threshold(roots, tmp_path, value):
    add_photo(roots, "a", alpha=np.full((H, W), value, np.uint8))
    album3d.build_album3d(["a"], *roots, tmp_path / "out")
    s = read_scene(tmp_path / "out", "a")
    assert s["person"] is None and s["meta"]["person_bbox"] is None


def test_cards_only_keeps_scenes_and_needs_them(roots, tmp_path):
    add_photo(roots, "a")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="without --cards"):
        album3d.build_album3d(["a"], *roots, out, cards_only=True)
    album3d.build_album3d(["a"], *roots, out)
    full, scene = read_cards(out), (out / "scenes" / "a.js").read_bytes()
    (roots[0] / "a" / "album.json").write_text(json.dumps({"place": "永樂町"}), encoding="utf-8")
    album3d.build_album3d(["a"], *roots, out, cards_only=True)
    assert read_cards(out) == [{**full[0], "place": "永樂町"}]
    assert (out / "scenes" / "a.js").read_bytes() == scene


def test_dilate_px_follows_the_photo_config(roots, tmp_path):
    """The AI transparency view repeats M4's dilation, so data.js must carry the radius M4 used."""
    add_photo(roots, "a")
    add_photo(roots, "b")
    out = tmp_path / "out"
    album3d.build_album3d(["a", "b"], *roots, out)
    scene = (out / "scenes" / "b.js").read_bytes()
    (roots[0] / "b" / "config.yaml").write_text("m4: {dilate_px: 22}", encoding="utf-8")
    album3d.build_album3d(["a", "b"], *roots, out, cards_only=True)
    assert [c["dilate_px"] for c in read_cards(out)] == [15, 22]
    assert (out / "scenes" / "b.js").read_bytes() == scene


def test_showcase_cards_have_distinct_places():
    places = [album3d.card(album3d.ROOT / "samples" / pid)["place"] for pid in album3d.DEFAULT_PHOTOS]
    assert all(p and re.search(r"[\u4e00-\u9fff]", p) for p in places)
    assert len(set(places)) == len(album3d.DEFAULT_PHOTOS)


def read_i18n():
    text = (album3d.ASSETS / "i18n.js").read_text(encoding="utf-8").strip()
    assert text.startswith("window.ALBUM_I18N = ") and text.endswith(";")
    return json.loads(text.removeprefix("window.ALBUM_I18N = ").removesuffix(";"))


def test_i18n_js_locales_have_matching_keys_and_placeholders():
    locales = read_i18n()
    assert set(locales) == {"zh-Hant", "en"}

    def leaves(node, path=()):
        if isinstance(node, dict):
            assert node, path
            for k, v in node.items():
                yield from leaves(v, (*path, k))
        elif isinstance(node, list):
            yield (*path, "#len"), len(node)
            for i, v in enumerate(node):
                yield from leaves(v, (*path, str(i)))
        else:
            assert isinstance(node, str) and node.strip(), path
            yield path, node

    zh, en = dict(leaves(locales["zh-Hant"])), dict(leaves(locales["en"]))
    assert zh.keys() == en.keys()
    for key, value in zh.items():
        if key[-1] == "#len":
            assert value == en[key], key
        else:
            assert set(re.findall(r"\{(\w+)\}", value)) == set(re.findall(r"\{(\w+)\}", en[key])), key
    # every key the page and the script ask for exists
    html, js = ((album3d.ASSETS / n).read_text(encoding="utf-8") for n in ("index.html", "album3d.js"))
    used = set(re.findall(r'data-i18n(?:-aria)?="([\w.]+)"', html)) | set(re.findall(r'\bt\("([\w.]+)"', js))
    assert used
    for key in used:
        assert tuple(key.split(".")) in zh, key
    # the Chinese defaults in the HTML are the zh-Hant strings (no-JS and first paint show the same text)
    for key, text in re.findall(r'data-i18n="([\w.]+)"[^>]*>([^<]*)<', html):
        assert zh[tuple(key.split("."))] == text, key


def test_lang_toggle_text_is_in_the_bundled_fonts():
    from fontTools.ttLib import TTFont
    html = (album3d.ASSETS / "index.html").read_text(encoding="utf-8")
    button = re.search(r'<button[^>]*id="lang-toggle"[^>]*>(.*?)</button>', html, re.S).group(1)
    visible = re.sub(r"<[^>]+>", "", button)
    assert visible == "中文 / EN"
    for font in sorted((album3d.ASSETS / "fonts").glob("*.woff2")):
        cmap = TTFont(font).getBestCmap()
        missing = [c for c in visible if ord(c) not in cmap]
        assert not missing, (font.name, missing)


def test_album_en_json_loading_validation_and_fallback(roots):
    samples = roots[0]
    plain = write_sample(samples, "plain")
    c = album3d.card(plain)
    assert c["place"] is None and c["en"]["place"] is None and c["en"]["caption"] is None
    assert c["en"]["questions"] == list(album3d.DEFAULT_QUESTIONS_EN) and c["en"]["holding"] is None

    full = write_sample(samples, "full")
    (full / "album.json").write_text(json.dumps({"place": "永樂町", "caption": "市場入口。"}), encoding="utf-8")
    (full / "album.en.json").write_text(json.dumps(
        {"place": "Eiraku-chō", "caption": "A market entrance.", "questions": ["One?", "Two?"]}), encoding="utf-8")
    c = album3d.card(full)
    assert (c["place"], c["caption"], c["questions"]) == ("永樂町", "市場入口。", list(album3d.DEFAULT_QUESTIONS))
    assert c["en"] == {"place": "Eiraku-chō", "caption": "A market entrance.", "questions": ["One?", "Two?"],
                       "holding": None}

    # English questions only: place and caption stay None so the viewer falls back to the Chinese text
    (full / "album.en.json").write_text(json.dumps({"questions": ["One?", "Two?", "Three?"]}), encoding="utf-8")
    c = album3d.card(full)
    assert c["en"]["place"] is None and c["en"]["caption"] is None and len(c["en"]["questions"]) == 3

    for name in ("album.json", "album.en.json"):
        for bad in ({"questions": ["one"]}, {"questions": "one two"}, {"questions": ["a", " "]},
                    {"questions": ["a", "b", "c", "d"]}, {"place": ["臺北"]}, {"place": 3}, {"place": True},
                    {"place": " "}, {"caption": 1940}, {"caption": ""}):
            sample = samples / "bad"
            if sample.exists():
                shutil.rmtree(sample)
            write_sample(samples, "bad")
            (sample / name).write_text(json.dumps(bad), encoding="utf-8")
            with pytest.raises(ValueError, match=r"questions|place|caption"):
                album3d.card(sample)
    (samples / "bad" / "album.en.json").write_text(json.dumps({"place": None, "caption": None}), encoding="utf-8")
    assert album3d.card(samples / "bad")["en"]["place"] is None

    assert set(album3d.HOLDINGS_EN) == set(album3d.HOLDINGS)
    held = write_sample(samples, "held", source={**VALID_SOURCE, "url": next(iter(album3d.HOLDINGS))})
    c = album3d.card(held)
    url = next(iter(album3d.HOLDINGS))
    assert c["holding"] == album3d.HOLDINGS[url]
    assert c["en"]["holding"] == {"name": album3d.HOLDINGS_EN[url], "url": album3d.HOLDINGS[url]["url"]}
    assert all(name.isascii() for name in album3d.HOLDINGS_EN.values())


def test_showcase_cards_have_complete_distinct_english_metadata():
    sample_dirs = [p for p in sorted((album3d.ROOT / "samples").iterdir()) if (p / "source.json").is_file()]
    assert len(sample_dirs) >= 11
    for sample in sample_dirs:
        assert (sample / "album.en.json").is_file(), sample.name
        c = album3d.card(sample)
        assert len(c["en"]["questions"]) == len(c["questions"]), sample.name
        assert c["en"]["questions"] != list(album3d.DEFAULT_QUESTIONS_EN), sample.name
        assert c["en"]["place"] and not re.search(r"[\u4e00-\u9fff]", c["en"]["place"]), sample.name
        assert all(not re.search(r"[\u4e00-\u9fff]", q) for q in c["en"]["questions"]), sample.name
        assert "・" not in c["en"]["place"], sample.name  # English uses " · "
    places = [album3d.card(album3d.ROOT / "samples" / pid)["en"]["place"] for pid in album3d.DEFAULT_PHOTOS]
    assert len(set(places)) == len(album3d.DEFAULT_PHOTOS)


def test_processed_samples_order_and_filter(roots):
    for pid in ("zzz", "kensei-bike", "golden", "_scratch"):
        add_photo(roots, pid)
    write_sample(roots[0], "unprocessed")
    assert album3d.processed_samples(*roots) == ["golden", "kensei-bike", "zzz"]


def test_every_photo_has_one_kind_of_mount():
    """No tape + clip + brass mixes; the close-set contents grid gets no diagonal tape."""
    js = (album3d.ASSETS / "album3d.js").read_text(encoding="utf-8")
    brass = re.search(r"const BRASS = (\[.*?\]);", js).group(1)
    for name in ("GRID_MOUNTS", "PAGE_MOUNTS"):
        block = re.search(rf"const {name} = (\[.*?\]);", js, re.S).group(1).replace("BRASS", brass)
        mounts = json.loads(re.sub(r",\s*\]", "]", block))
        for mount in mounts:
            assert len({deco.split()[0] for deco in mount}) == 1, mount
            assert name == "PAGE_MOUNTS" or mount[0].startswith("brass") or len(mount) == 1, mount


def test_bundle_opens_from_file_url():
    """No server: no fetch/XHR, no external script, style, font or image."""
    for name in ("index.html", "album3d.css", "album3d.js", "i18n.js"):
        text = (album3d.ASSETS / name).read_text(encoding="utf-8")
        assert not re.search(r"\bfetch\s*\(|XMLHttpRequest|@import|import\s*\(|type=\"module\"", text), name
        assert not re.search(r"(src|href)\s*=\s*\"(https?:)?//", text), name
        assert not re.search(r"url\(\s*[\"']?(https?:)?//", text), name
    html = (album3d.ASSETS / "index.html").read_text(encoding="utf-8")
    for name in ("album3d.css", "data.js", "album3d.js", "i18n.js"):
        assert f'"{name}"' in html
    assert '"style.css"' not in html  # self-contained since T-22
    # UI strings load before the script that uses them
    assert html.index('<script src="i18n.js"') < html.index('<script src="album3d.js"')
    js = (album3d.ASSETS / "album3d.js").read_text(encoding="utf-8")
    assert not re.search(r"history\.(replace|push)State\s*\(", js)  # may throw on file://


def test_page_has_ai_view_and_worksheets_and_no_range_slider():
    html, css, js = ((album3d.ASSETS / n).read_text(encoding="utf-8") for n in ("index.html", "album3d.css", "album3d.js"))
    for node in ("ai-toggle", "ai-overlay", "ai-legend", "print-sheets", "walk-in", "walk-out"):
        assert f'id="{node}"' in html, node
    assert re.search(r'id="ai-toggle"[^>]*aria-pressed="false"', html)
    assert "人物：原照片像素（未生成）" in html and "背景：AI（LaMa）補全區" in html
    assert "陪伴 3 不" in html and "這段時光由您來說" in html
    for text in (html, css, js):
        assert not re.search(r"range-(control|toggle|panel|value)|type=\"range\"", text)
    for hook in ("fps", "ready", "paused", "open", "enter3D", "leave3D", "render", "setRange", "range", "flipping",
                 "animSpeed", "toggleAIView", "aiView", "lang", "setLang"):
        assert re.search(rf"\b{hook}\b", js.split("window.__album = {", 1)[1].split("};", 1)[0]), hook
    # the album page holds no controls: they lie on the desk, after the book
    left_page = html.split('<article id="photo"', 1)[1].split('class="page left"', 1)[1].split('class="page right"', 1)[0]
    assert "<button" not in left_page and "still-note" not in html and "ai-note" not in html
    dock = html.split('<div class="view-dock">', 1)[1]
    for node in ("walk-in", "walk-out", "ai-toggle", "ai-legend", "status"):
        assert f'id="{node}"' in dock, node
    # every id the script looks up exists in the page
    for node in re.findall(r'\$\("([\w-]+)"\)', js):
        assert f'id="{node}"' in html, node
    assert not re.search(r"(#still|#view|\.stage (img|canvas))[^{}]*\{[^}]*\bfilter\s*:", css)
    # one language switch for the whole album, outside the cover and the book
    assert html.count('id="lang-toggle"') == 1
    toggle_at = html.index('id="lang-toggle"')
    cover = html.index('<div class="cover" id="cover"')
    assert not cover < toggle_at < html.index("<!-- A4 worksheets")
    for book in re.finditer(r'<div class="book">', html):
        assert not book.start() < toggle_at < html.index("</div>\n      </div>", book.start()) + 20
    assert ":lang(en)" not in css and 'html[lang="en"]' in css


def test_js_dilation_matches_dilate_person_mask(tmp_path):
    """The overlay shows exactly the region M4 handed to LaMa."""
    node = shutil.which("node")
    if not node:
        pytest.skip("needs Node.js")
    js = (album3d.ASSETS / "album3d.js").read_text(encoding="utf-8")
    block = js.split("// <dilate>", 1)[1].split("// </dilate>", 1)[0].split("\n", 1)[1]
    mask = np.random.default_rng(0).random((61, 83)) > 0.995
    mask[0, 0] = mask[60, 40:50] = mask[25:40, 70:83] = True  # corners and borders too
    for r in (0, 1, 4, 15, 22):
        script = tmp_path / "dilate.js"
        script.write_text(f"{block}\nprocess.stdout.write(dilateEllipse(Uint8Array.from("
                          f"{mask.astype(int).ravel().tolist()}), 83, 61, {r}).join(''));", encoding="utf-8")
        out = subprocess.run([node, str(script)], capture_output=True, text=True, check=True).stdout
        got = np.array([c == "1" for c in out]).reshape(mask.shape)
        np.testing.assert_array_equal(got, dilate_person_mask(mask.astype(np.uint8) * 255, r), err_msg=f"r={r}")


# ---------------------------------------------------------------- refusals: nothing may be written

def refused(roots, ids, out, match):
    with pytest.raises(ValueError, match=match):
        album3d.build_album3d(ids, *roots, out)
    assert not out.exists()


def test_rejects_invalid_or_disallowed_license(roots, tmp_path):
    add_photo(roots, "good")
    add_photo(roots, "sa", source={**VALID_SOURCE, "license": "CC BY-SA"})
    add_photo(roots, "none", source=None)
    add_photo(roots, "empty", source={**VALID_SOURCE, "author": ""})
    out = tmp_path / "out"
    refused(roots, ["good", "sa"], out, "not allowed")
    refused(roots, ["good", "none"], out, "source.json")
    refused(roots, ["good", "empty"], out, "author")


def test_rejects_unprocessed_unknown_and_bad_questions(roots, tmp_path):
    add_photo(roots, "a")
    (roots[1] / "a" / "bg_depth.npy").unlink()
    add_photo(roots, "q")
    (roots[0] / "q" / "album.json").write_text(json.dumps({"questions": ["one"]}), encoding="utf-8")
    out = tmp_path / "out"
    refused(roots, ["a"], out, "bg_depth.npy")
    refused(roots, ["nope"], out, "no sample folder")
    refused(roots, ["q"], out, "questions")


def test_rejects_layers_of_different_size(roots, tmp_path):
    add_photo(roots, "a")
    save_npy(roots[1] / "a" / "bg_depth.npy", np.full((H, W - 8), 3.0, np.float32))
    with pytest.raises(ValueError, match="size"):
        album3d.build_album3d(["a"], *roots, tmp_path / "out")
