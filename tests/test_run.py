import json

import pytest

import run
from conftest import VALID_SOURCE, write_sample


def test_copies_inputs(roots):
    samples, photos = roots
    write_sample(samples, "a")
    photo_dir = run.prepare_photo_dir("a", samples=samples, photos=photos)
    assert (photo_dir / "original.png").exists()
    assert (photo_dir / "source.json").exists()


def test_refuses_missing_source(roots):
    samples, photos = roots
    write_sample(samples, "a", source=None)
    with pytest.raises(run.InputError, match="missing source.json"):
        run.prepare_photo_dir("a", samples=samples, photos=photos)
    assert not (photos / "a").exists()


@pytest.mark.parametrize("license_", ["CC BY-SA", "CC BY-NC", "All rights reserved", ""])
def test_refuses_bad_license(roots, license_):
    samples, photos = roots
    write_sample(samples, "a", source={**VALID_SOURCE, "license": license_})
    with pytest.raises(run.InputError):
        run.prepare_photo_dir("a", samples=samples, photos=photos)


def test_refuses_missing_key(roots):
    samples, photos = roots
    src = dict(VALID_SOURCE)
    del src["url"]
    write_sample(samples, "a", source=src)
    with pytest.raises(run.InputError, match="url"):
        run.prepare_photo_dir("a", samples=samples, photos=photos)


def test_refuses_invalid_json(roots):
    samples, photos = roots
    d = write_sample(samples, "a")
    (d / "source.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(run.InputError, match="not valid JSON"):
        run.prepare_photo_dir("a", samples=samples, photos=photos)


def test_module_plan():
    assert run.module_plan("25d", None) == ["m1", "m2", "m3", "m4", "m6"]
    assert run.module_plan("dynamic", None) == ["m1", "m2", "m3", "m4", "m5", "m6"]
    assert run.module_plan("25d", ["m4"]) == ["m4"]
    with pytest.raises(SystemExit):
        run.module_plan("25d", ["m9"])


def test_only_m1_runs(roots):
    samples, photos = roots
    write_sample(samples, "a")
    photo_dir = run.run_photo("a", "25d", ["m1"], samples, photos)
    assert (photo_dir / "restored.png").exists()
    meta = json.loads((photo_dir / "meta.json").read_text(encoding="utf-8"))
    assert meta["runs"][-1]["module"] == "m1"


def test_dynamic_needs_motion_mask(roots):
    samples, photos = roots
    write_sample(samples, "a")
    with pytest.raises(run.InputError, match="motion_mask"):
        run.run_photo("a", "dynamic", None, samples, photos)


@pytest.mark.parametrize("license_", ["Public domain", "CC0", "CC BY"])
def test_accepts_allowed_licenses(roots, license_):
    samples, photos = roots
    write_sample(samples, "a", source={**VALID_SOURCE, "license": license_})
    run.prepare_photo_dir("a", samples=samples, photos=photos)


@pytest.mark.parametrize("bad", [None, [], {}, False, 3, "   "])
def test_refuses_non_text_fields(roots, bad):
    samples, photos = roots
    write_sample(samples, "a", source={**VALID_SOURCE, "url": bad})
    with pytest.raises(run.InputError, match="url"):
        run.prepare_photo_dir("a", samples=samples, photos=photos)


def test_refuses_unhashable_license_cleanly(roots):
    samples, photos = roots
    write_sample(samples, "a", source={**VALID_SOURCE, "license": ["CC0"]})
    with pytest.raises(run.InputError):
        run.prepare_photo_dir("a", samples=samples, photos=photos)


def test_year_may_be_int(roots):
    samples, photos = roots
    write_sample(samples, "a", source={**VALID_SOURCE, "year": 1930})
    run.prepare_photo_dir("a", samples=samples, photos=photos)


def test_refuses_non_object_and_non_utf8(roots):
    samples, photos = roots
    d = write_sample(samples, "a")
    (d / "source.json").write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(run.InputError, match="JSON object"):
        run.prepare_photo_dir("a", samples=samples, photos=photos)
    (d / "source.json").write_bytes(json.dumps(VALID_SOURCE).encode("utf-16"))
    with pytest.raises(run.InputError):
        run.prepare_photo_dir("a", samples=samples, photos=photos)


def test_refuses_missing_original(roots):
    samples, photos = roots
    d = write_sample(samples, "a")
    (d / "original.png").unlink()
    with pytest.raises(run.InputError, match="original.png"):
        run.prepare_photo_dir("a", samples=samples, photos=photos)


def test_motion_mask_copied_only_when_m5_runs(roots):
    samples, photos = roots
    d = write_sample(samples, "a")
    (d / "motion_mask.png").write_bytes((d / "original.png").read_bytes())
    photo_dir = run.prepare_photo_dir("a", ["m1"], samples=samples, photos=photos)
    assert not (photo_dir / "motion_mask.png").exists()
    (photo_dir / "motion_mask.png").write_bytes(b"m5 output")  # pretend M5 wrote its mask
    run.prepare_photo_dir("a", ["m6"], samples=samples, photos=photos)
    assert (photo_dir / "motion_mask.png").read_bytes() == b"m5 output"  # not clobbered
    run.prepare_photo_dir("a", ["m5", "m6"], samples=samples, photos=photos)
    assert (photo_dir / "motion_mask.png").read_bytes() == (d / "motion_mask.png").read_bytes()


def test_stale_optional_inputs_removed(roots):
    samples, photos = roots
    d = write_sample(samples, "a")
    (d / "config.yaml").write_text("camera:\n  path: pan_lr\n", encoding="utf-8")
    photo_dir = run.prepare_photo_dir("a", samples=samples, photos=photos)
    assert (photo_dir / "config.yaml").exists()
    (d / "config.yaml").unlink()
    run.prepare_photo_dir("a", samples=samples, photos=photos)
    assert not (photo_dir / "config.yaml").exists()


def test_m5_without_mask_refused_even_with_only(roots):
    samples, photos = roots
    write_sample(samples, "a")
    with pytest.raises(run.InputError, match="motion_mask"):
        run.run_photo("a", "dynamic", ["m5"], samples, photos)
    assert not (photos / "a").exists()


def test_bad_config_yaml_is_input_error(roots):
    samples, photos = roots
    d = write_sample(samples, "a")
    (d / "config.yaml").write_text("- just\n- a list\n", encoding="utf-8")
    with pytest.raises(run.InputError, match="mapping"):
        run.run_photo("a", "25d", ["m1"], samples, photos)
    (d / "config.yaml").write_text("camera: [unclosed\n", encoding="utf-8")
    with pytest.raises(run.InputError, match="YAML"):
        run.run_photo("a", "25d", ["m1"], samples, photos)


def test_per_photo_config_takes_effect(roots):
    samples, photos = roots
    d = write_sample(samples, "a", size=(64, 128))
    (d / "config.yaml").write_text("m1:\n  max_long_side: 64\n", encoding="utf-8")
    photo_dir = run.run_photo("a", "25d", ["m1"], samples, photos)
    from src.common.io import load_rgb
    img = load_rgb(photo_dir / "restored.png")
    assert img.shape == (32, 64, 3)
    assert img[0, 0].tolist() == [200, 0, 0]  # red preserved through M1


@pytest.mark.parametrize("only", ["", "m1,", ",", "m9"])
def test_bad_only_rejected(only):
    with pytest.raises(SystemExit):
        run.module_plan("25d", [m.strip() for m in only.split(",")])


@pytest.fixture
def cli(roots, monkeypatch, tmp_path):
    samples, photos = roots
    monkeypatch.setattr(run, "SAMPLES", samples)
    monkeypatch.setattr(run, "PHOTOS", photos)
    monkeypatch.setattr(run, "OUTPUTS", tmp_path / "outputs")
    return samples, photos, tmp_path / "outputs"


def test_main_exit_codes(cli):
    samples, photos, outputs = cli
    write_sample(samples, "good")
    write_sample(samples, "bad", source=None)
    (samples / ".ipynb_checkpoints").mkdir()
    assert run.main(["--photo", "good", "--only", "m1"]) == 0
    assert run.main(["--photo", "bad", "--only", "m1"]) == 2
    assert run.main(["--all", "--only", "m1"]) == 1  # good ok, bad fails, hidden dir skipped
    assert (photos / "good" / "restored.png").exists()
    assert not (photos / ".ipynb_checkpoints").exists()
    with pytest.raises(SystemExit):
        run.main(["--all", "--only", "m9"])


def test_all_copies_video_only_when_m6_ran(cli):
    samples, photos, outputs = cli
    write_sample(samples, "good")
    run.main(["--photo", "good", "--only", "m1"])
    (photos / "good" / "out_25d.mp4").write_bytes(b"old video")
    assert run.main(["--all", "--only", "m1"]) == 0
    assert not (outputs / "videos").exists()
