import json

import pytest

import run
from conftest import VALID_SOURCE, write_sample


def test_copies_inputs(roots):
    samples, photos = roots
    write_sample(samples, "a")
    photo_dir = run.prepare_photo_dir("a", samples, photos)
    assert (photo_dir / "original.png").exists()
    assert (photo_dir / "source.json").exists()


def test_refuses_missing_source(roots):
    samples, photos = roots
    write_sample(samples, "a", source=None)
    with pytest.raises(run.InputError, match="missing source.json"):
        run.prepare_photo_dir("a", samples, photos)
    assert not (photos / "a").exists()


@pytest.mark.parametrize("license_", ["CC BY-SA", "CC BY-NC", "All rights reserved", ""])
def test_refuses_bad_license(roots, license_):
    samples, photos = roots
    write_sample(samples, "a", source={**VALID_SOURCE, "license": license_})
    with pytest.raises(run.InputError):
        run.prepare_photo_dir("a", samples, photos)


def test_refuses_missing_key(roots):
    samples, photos = roots
    src = dict(VALID_SOURCE)
    del src["url"]
    write_sample(samples, "a", source=src)
    with pytest.raises(run.InputError, match="url"):
        run.prepare_photo_dir("a", samples, photos)


def test_refuses_invalid_json(roots):
    samples, photos = roots
    d = write_sample(samples, "a")
    (d / "source.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(run.InputError, match="not valid JSON"):
        run.prepare_photo_dir("a", samples, photos)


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
