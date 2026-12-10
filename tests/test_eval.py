"""eval/ helpers (docs/spec.md section 6). CPU only: no model weights, no NYU data, no GPU."""
from __future__ import annotations

import json
from argparse import Namespace

import numpy as np
import pytest

from eval import aging, common, exp1_eval, exp1_svd_baseline, exp2_aging
from run import InputError
from src.common.config import load_config
from src.common.io import load_rgb, save_gray, save_rgb
from src.m6_camera import encode_mp4, run as run_m6
from tests.conftest import VALID_SOURCE, write_sample
from tests.test_m6 import write_synthetic


# ---------------------------------------------------------------- guards

def write_photo(photos, photo_id, k_source, model):
    d = photos / photo_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "K.json").write_text(json.dumps({"source": k_source}), encoding="utf-8")
    # an old m2 run first: only the newest one counts
    runs = [{"module": "m2", "model": "old"}, {"module": "m2", "model": model}, {"module": "m6", "model": "x"}]
    (d / "meta.json").write_text(json.dumps({"runs": runs}), encoding="utf-8")
    return d


DAV2 = common.DAV2_MODEL_ID
PRO = "apple/ml-depth-pro"


def test_m2_guard_accepts_the_configured_model(roots):
    samples, photos = roots
    pro, dav2 = write_sample(samples, "pro"), write_sample(samples, "dav2")
    (dav2 / "config.yaml").write_text("m2:\n  model: depth_anything_v2\n", encoding="utf-8")
    assert common.check_photo_m2_model(pro, write_photo(photos, "pro", "depthpro", PRO))["match"]
    audit = common.check_photo_m2_model(dav2, write_photo(photos, "dav2", "fov", DAV2))
    assert audit == {"expected_m2": "depth_anything_v2", "m2_model": DAV2, "k_source": "fov", "match": True}


@pytest.mark.parametrize("k_source, model", [("fov", DAV2), ("fov", PRO), ("depthpro", DAV2)])
def test_m2_guard_refuses_mismatch_unless_allowed(roots, k_source, model):
    samples, photos = roots
    sample, photo = write_sample(samples, "x"), write_photo(photos, "x", k_source, model)
    with pytest.raises(common.EvalInputError, match="allow-m2-mismatch"):
        common.check_photo_m2_model(sample, photo)
    assert common.check_photo_m2_model(sample, photo, allow_mismatch=True)["match"] is False


def test_m2_guard_never_allows_a_missing_photo(roots):
    samples, photos = roots
    with pytest.raises(common.EvalInputError, match="missing"):
        common.check_photo_m2_model(write_sample(samples, "x"), photos / "x", allow_mismatch=True)


def test_official_samples_expect_the_decided_models():
    """docs/decisions.md 2026-12-01: DAv2 only for these two photos."""
    got = {p: load_config(common.SAMPLES / p / "config.yaml")["m2"]["model"]
           for p in common.resolve_photo_ids(None, True)}
    assert {p for p, m in got.items() if m == "depth_anything_v2"} == {"taroko-gorge", "market-entrance"}
    assert set(common.SHOWCASE) <= set(got) and set(common.DYNAMIC_SUBSET) <= set(common.SHOWCASE)


@pytest.mark.parametrize("main", [exp1_svd_baseline.main, exp1_eval.main])
def test_scripts_refuse_a_photo_without_an_allowed_license(roots, monkeypatch, capsys, main):
    samples, photos = roots
    write_sample(samples, "bad", source={**VALID_SOURCE, "license": "CC BY-SA"})
    with pytest.raises(InputError):
        common.validate_public_sample(samples / "bad")
    for module in (exp1_svd_baseline, exp1_eval):
        monkeypatch.setattr(module, "SAMPLES", samples)
        monkeypatch.setattr(module, "PHOTOS", photos)
    assert main(["--photos", "bad", "--allow-m2-mismatch"]) == 2
    assert "license" in capsys.readouterr().err


@pytest.mark.parametrize("module", [exp1_svd_baseline, exp1_eval, exp2_aging])
def test_help(module, capsys):
    with pytest.raises(SystemExit) as e:
        module.main(["--help"])
    assert e.value.code == 0 and "usage" in capsys.readouterr().out


# ---------------------------------------------------------------- Exp 1(a): SVD settings

@pytest.mark.parametrize("wh, expected", [((1536, 1000), (896, 576)), ((1000, 1536), (576, 896)),
                                          ((1024, 576), (1024, 576)), ((1536, 1536), (576, 576)),
                                          ((3000, 100), (1024, 64)), ((300, 200), (896, 576))])
def test_svd_size(wh, expected):
    size = exp1_svd_baseline.svd_size(*wh)
    assert size == expected
    assert all(s % 64 == 0 for s in size)
    assert max(size) <= 1024 and min(size) <= 576


def test_svd_size_of_every_sample_keeps_aspect():
    for w, h in [(1536, h) for h in range(1000, 1128, 8)]:
        sw, sh = exp1_svd_baseline.svd_size(w, h)
        assert abs((sw / sh) / (w / h) - 1) < 0.06


@pytest.mark.parametrize("free, offload, chunking, decode", [(23.5, False, False, 8), (22, False, False, 8),
                                                             (16, True, False, 4), (10.5, True, True, 2)])
def test_memory_plan(free, offload, chunking, decode):
    assert exp1_svd_baseline.memory_plan(free) == {"cpu_offload": offload, "forward_chunking": chunking,
                                                   "decode_chunk_size": decode}


def test_svd_options_come_from_config_and_flags_win():
    cfg = load_config()
    flags = dict.fromkeys(["max_side", "seed", "motion_bucket_id", "frames", "fps", "crf"])
    opts = exp1_svd_baseline.photo_options(cfg, Namespace(**flags), 1536, 1000)
    assert opts == {"seed": 0, "motion_bucket_id": 40, "frames": 25, "fps": 8, "crf": 18, "svd_size": [896, 576]}
    opts = exp1_svd_baseline.photo_options(cfg, Namespace(**{**flags, "seed": 7, "max_side": 512}), 1536, 1000)
    assert opts["seed"] == 7 and max(opts["svd_size"]) <= 512


# ---------------------------------------------------------------- Exp 1: faces

def face(x, y, size=40.0, emb=(1.0, 0.0)):
    return {"bbox": np.array([x - size / 2, y - size / 2, x + size / 2, y + size / 2]), "emb": np.array(emb)}


def test_cosine():
    assert exp1_eval.cosine(np.array([1, 0]), np.array([5, 0])) == pytest.approx(1)
    assert exp1_eval.cosine(np.array([1, 0]), np.array([0, 2])) == pytest.approx(0)
    assert exp1_eval.cosine(np.zeros(2), np.ones(2)) == 0


def test_reference_faces_on_person_and_large_enough():
    alpha = np.zeros((200, 200), np.uint8)
    alpha[50:150, 50:150] = 255
    refs = exp1_eval.reference_faces([face(100, 100), face(20, 20), face(60, 60, size=20), face(500, 500)], alpha)
    assert [(r["height_px"], r["testable"]) for r in refs] == [(40, True), (20, False)]


def test_homography_matching_ignores_a_more_similar_face_elsewhere():
    """The changed face at the right place is scored, not the identical-looking one at the wrong place."""
    ref = {**face(100, 100), "height_px": 40.0, "testable": True}
    H = np.array([[1.08, 0, 5], [0, 1.08, -3], [0, 0, 1]])
    at = 1.08 * 100 + 5, 1.08 * 100 - 3
    changed, lookalike = face(*at, emb=(0.0, 1.0)), face(300, 100, emb=(1.0, 0.0))
    followed = exp1_eval.follow_by_homography([ref], [[lookalike, changed], [lookalike]], np.stack([H, H]))
    assert followed[0][0] is changed and followed[1][0] is None
    summary, rows = exp1_eval.face_scores([ref], followed)
    assert summary["arcface_mean"] == pytest.approx(0) and summary["face_det_rate"] == 0.5
    assert len(rows) == 1


def test_matching_is_one_to_one():
    a, b = face(100, 100)["bbox"], face(110, 100)["bbox"]
    assert exp1_eval.match_faces([a, b], [face(101, 100)["bbox"]], [0.5, 0.5]) == [0, None]
    assert exp1_eval.match_faces([a, b], [face(109, 100)["bbox"], face(101, 100)["bbox"]], [0.5, 0.5]) == [1, 0]
    assert exp1_eval.match_faces([a], [], [0.5]) == [None]


def test_tracking_follows_drift_survives_a_miss_and_rejects_a_jump():
    refs = [face(100, 100)]
    frames = [[face(110, 100)], [face(130, 100)], [], [face(160, 100)], [face(400, 100)]]
    got = exp1_eval.follow_by_tracking(refs, frames)
    assert [r[0] is not None for r in got] == [True, True, False, True, False]


def test_face_scores_without_faces_or_with_tiny_faces():
    summary, rows = exp1_eval.face_scores([], [])
    assert summary["n_ref_faces"] == 0 and summary["arcface_mean"] is None and rows == []
    tiny = {**face(0, 0, size=10), "height_px": 10.0, "testable": False}
    summary, rows = exp1_eval.face_scores([tiny], [[None], [None]])
    assert summary["n_untestable_faces"] == 1 and summary["face_det_rate"] is None  # untestable, not 0 %


# ---------------------------------------------------------------- Exp 1: person MAE and RAFT error

def test_person_region_mae():
    rng = np.random.default_rng(0)
    img = rng.integers(0, 200, (60, 80, 3), dtype=np.uint8)
    alpha = np.zeros((60, 80), np.uint8)
    alpha[10:50, 20:60] = 255
    Hs = np.stack([np.eye(3)] * 2)
    frames = np.stack([img, img])
    assert exp1_eval.person_region_mae(frames, img, alpha, Hs, 5) == 0
    outside = frames.copy()
    outside[:, :, 65:] = 255  # background changes do not count
    assert exp1_eval.person_region_mae(outside, img, alpha, Hs, 5) == 0
    inside = frames.copy()
    inside[1, 10:50, 20:60] += 10
    assert exp1_eval.person_region_mae(inside, img, alpha, Hs, 5) == pytest.approx(5)
    assert exp1_eval.person_region_mae(frames, img, np.zeros_like(alpha), Hs, 5) is None


def test_raft_size():
    assert exp1_eval.raft_size(1536, 1000, 576) == (576, 376)
    assert exp1_eval.raft_size(1000, 1536, 576) == (376, 576)
    assert min(exp1_eval.raft_size(1536, 200, 576)) >= 128


def constant_flow(h, w, dx):
    return np.dstack([np.full((h, w), dx), np.zeros((h, w))]).astype(np.float32)


def test_flow_valid_mask():
    h, w = 20, 30
    ok = exp1_eval.flow_valid_mask(constant_flow(h, w, 3), constant_flow(h, w, -3))
    assert ok[:, :w - 3].all() and not ok[:, w - 3:].any()  # consistent, but the last 3 columns leave the image
    assert not exp1_eval.flow_valid_mask(constant_flow(h, w, 3), constant_flow(h, w, 3)).any()  # inconsistent


def test_warping_error_sees_correct_flow_and_reports_motion():
    texture = np.random.default_rng(0).integers(0, 256, (128, 200, 3), dtype=np.uint8)
    frames = np.stack([texture[:, 4 - i:196 - i] for i in range(3)])  # content moves 1 px right per frame
    h, w = frames.shape[1:3]

    def true_flow(a, b):
        forward = next(i for i in range(3) if np.array_equal(a, frames[i])) < \
            next(i for i in range(3) if np.array_equal(b, frames[i]))
        return constant_flow(h, w, 1 if forward else -1)
    good = exp1_eval.warping_error(frames, true_flow, w)
    still = exp1_eval.warping_error(frames, lambda a, b: constant_flow(h, w, 0), w)
    assert good["raft_warp_err"] == pytest.approx(0, abs=1e-4) and good["mean_flow_px"] == pytest.approx(1)
    assert 0.98 < good["raft_valid_frac"] < 1
    assert still["raft_warp_err"] > 20 and still["mean_flow_px"] == 0


# ---------------------------------------------------------------- Exp 1: whole evaluation, missing SVD

@pytest.fixture
def exp1_photo(roots, monkeypatch):
    """A synthetic photo with a rendered 25d video; photos/ and samples/ point at tmp_path."""
    samples, photos = roots
    write_sample(samples, "p")
    (samples / "p" / "config.yaml").write_text("frames: 3\n", encoding="utf-8")
    write_photo(photos, "p", "depthpro", PRO)
    h, w = 128, 192
    write_synthetic(photos / "p", h=h, w=w)  # rewrites K.json with source "fov"
    run_m6(photos / "p", load_config(samples / "p" / "config.yaml"))
    monkeypatch.setattr(exp1_eval, "SAMPLES", samples)
    monkeypatch.setattr(exp1_eval, "PHOTOS", photos)
    return samples, photos


def fake_faces(img):
    return [face(img.shape[1] / 4, img.shape[0] / 4, size=30)]


def fake_flow(a, b):
    return constant_flow(*a.shape[:2], 0)


def test_evaluate_photo_reports_missing_svd_as_not_run(exp1_photo, tmp_path):
    rows, _, picture = exp1_eval.evaluate_photo("p", tmp_path / "no-svd", None, fake_flow, 192)
    by = {r["version"]: r for r in rows}
    assert by["svd"]["status"] == by["dynamic"]["status"] == "not run"
    assert "T-17" in by["svd"]["note"]
    b = by["25d"]
    assert b["status"] == "ok" and b["n_frames"] == 3
    assert b["person_mae_pre"] < 0.01 and b["person_mae_decoded"] >= b["person_mae_pre"]
    assert b["mean_flow_px"] == 0 and picture.dtype == np.uint8 and picture.shape[1] == 4 * 480
    summary = exp1_eval.build_summary(rows, ["p"], 576, [])
    assert "not run" in summary and "NOT REPORTABLE" not in summary
    assert "NOT REPORTABLE" in exp1_eval.build_summary(rows, ["p"], 576, ["p"])


def test_evaluate_photo_with_all_three_versions(exp1_photo, tmp_path):
    samples, photos = exp1_photo
    img = load_rgb(photos / "p" / "restored.png")
    svd = tmp_path / "svd"
    svd.mkdir()
    encode_mp4(svd / "p.mp4", np.stack([img] * 3), 8, 18)
    for i in range(3):
        save_rgb(photos / "p" / "bg_frames" / f"{i:04d}.png", img)
    save_gray(photos / "p" / "person_alpha.png", np.full(img.shape[:2], 255, np.uint8))
    cfg = load_config(samples / "p" / "config.yaml")
    run_m6(photos / "p", {**cfg, "mode": "25d"})
    run_m6(photos / "p", {**cfg, "mode": "dynamic"})

    rows, faces, picture = exp1_eval.evaluate_photo("p", svd, fake_faces, fake_flow, 192)
    by = {r["version"]: r for r in rows}
    assert [r["status"] for r in rows] == ["ok"] * 3 and len(faces) == 3
    assert by["svd"].get("person_mae_pre") is None and "N/A" in by["svd"]["note"]
    assert by["svd"]["arcface_mean"] == pytest.approx(1)
    # the burned-in AI label lies on the person here, and must not count as a person change
    assert by["dynamic"]["person_mae_decoded"] == pytest.approx(by["25d"]["person_mae_decoded"], abs=0.2)
    labelled = exp1_eval.read_video(photos / "p" / "out_dynamic.mp4")
    Hs = exp1_eval.person_homographies(photos / "p", cfg)
    alpha = np.full(img.shape[:2], 255, np.uint8)
    assert exp1_eval.person_region_mae(labelled, img, alpha, Hs, 5) > by["dynamic"]["person_mae_decoded"] + 1


def test_evaluate_photo_refuses_a_video_of_another_size(exp1_photo, tmp_path):
    encode_mp4(tmp_path / "p.mp4", np.zeros((3, 64, 64, 3), np.uint8), 8, 18)
    with pytest.raises(exp1_eval.EvalInputError, match="64x64"):
        exp1_eval.evaluate_photo("p", tmp_path, None, None, 192)


def test_summary_tables_compare_the_same_photos():
    def row(photo, version, status="ok", value=0.5):
        return {"photo": photo, "version": version, "status": status, "arcface_mean": value, "arcface_min": value}
    ids = ["golden", "river-fishermen", "taroko-gorge"]
    rows = [row(p, "25d") for p in ids] + [row("golden", "svd", value=0.1), row("river-fishermen", "svd", value=0.3)]
    rows += [row("river-fishermen", "dynamic")]
    assert exp1_eval.matched_photos(rows, ids, ("svd", "25d")) == ["golden", "river-fishermen"]
    assert exp1_eval.matched_photos(rows, common.DYNAMIC_SUBSET, exp1_eval.VERSIONS) == ["river-fishermen"]
    a = exp1_eval.aggregate(rows, ["golden", "river-fishermen"], "svd")
    assert a["n"] == 2 and a["arcface_mean"] == pytest.approx(0.2) and a["arcface_min"] == 0.1
    # without any SVD run, (b) is still reported on every photo
    no_svd = [r for r in rows if r["version"] != "svd"]
    assert exp1_eval.matched_photos(no_svd, ids, ("svd", "25d")) == ids


# ---------------------------------------------------------------- Exp 2: aging

@pytest.fixture(scope="module")
def photo():
    rng = np.random.default_rng(0)
    x = np.linspace(0, 200, 96)[None, :, None] + rng.integers(0, 50, (72, 96, 3))
    return x.astype(np.uint8)


@pytest.mark.parametrize("condition", aging.CONDITIONS)
def test_aging_is_deterministic_and_changes_the_image(photo, condition):
    before = photo.copy()
    a = aging.age(photo, condition, 0, 5)
    aging.age(photo, "grain", 0, 6)  # other work in between makes no difference
    np.testing.assert_array_equal(a, aging.age(photo, condition, 0, 5))
    np.testing.assert_array_equal(photo, before)
    assert a.dtype == np.uint8 and a.shape == photo.shape
    assert np.array_equal(a, photo) == (condition == "clean")


@pytest.mark.parametrize("condition", ["grain", "scratch", "aged_all"])
def test_aging_seed_and_image_index_matter(photo, condition):
    a = aging.age(photo, condition, 0, 5)
    assert not np.array_equal(a, aging.age(photo, condition, 1, 5))
    assert not np.array_equal(a, aging.age(photo, condition, 0, 6))


def test_aging_properties(photo):
    gray = aging.age(photo, "grayscale", 0, 0)
    assert np.array_equal(gray[..., 0], gray[..., 1]) and np.array_equal(gray[..., 0], gray[..., 2])
    white = aging.age(np.full((8, 8, 3), 255, np.uint8), "sepia", 0, 0)[0, 0].astype(int)
    assert white[0] == 255 and white[0] > white[1] > white[2]
    assert aging.age(photo, "contrast_fade", 0, 0).std() < 0.6 * photo.std()
    assert len(aging.CONDITIONS) == len(set(aging.CONDITIONS)) == 9
    with pytest.raises(ValueError):
        aging.age(photo.astype(np.float32), "blur", 0, 0)


# ---------------------------------------------------------------- Exp 2: metrics

def test_abs_rel_and_delta():
    gt, pred = np.array([1.0, 2.0, 4.0]), np.array([1.1, 2.0, 6.0])
    assert exp2_aging.abs_rel(pred, gt) == pytest.approx((0.1 + 0 + 0.5) / 3)
    assert exp2_aging.delta_125(pred, gt) == pytest.approx(2 / 3)


def gt_map():
    v, u = np.mgrid[0:480, 0:640]
    return (1 + 4 * u / 640 + 2 * v / 480).astype(np.float32)


def test_valid_mask_is_eigen_crop_and_range():
    gt = gt_map()
    gt[100, 100], gt[101, 101], gt[102, 102] = 0, 10, np.nan
    ok = exp2_aging.valid_mask(gt)
    assert not ok[:45].any() and not ok[471:].any() and not ok[:, :41].any() and not ok[:, 601:].any()
    assert ok.sum() == (471 - 45) * (601 - 41) - 3


def test_affine_score_is_exact_up_to_scale_and_shift():
    gt = gt_map()
    s = exp2_aging.score({"disp": (3.7 / gt + 12).astype(np.float64)}, gt)
    assert s["AbsRel_aff"] == pytest.approx(0, abs=1e-6) and s["d1_aff"] == 1
    assert s["AbsRel_med"] > 0.05  # the shift breaks median scaling, which is why aff is the fair metric
    assert "AbsRel_raw" not in s


def test_affine_align_penalizes_inverted_disparity():
    gt = gt_map()
    s = exp2_aging.score({"disp": (-3.7 / gt + 12).astype(np.float64)}, gt)
    assert s["AbsRel_aff"] > 0.2 and s["d1_aff"] < 0.8


def test_metric_score_separates_scale_error():
    gt = gt_map()
    s = exp2_aging.score({"depth": 1.5 * gt, "f_px": 700.0}, gt)
    assert s["AbsRel_aff"] == pytest.approx(0, abs=1e-6) and s["AbsRel_med"] == pytest.approx(0, abs=1e-6)
    assert s["AbsRel_raw"] > 0.4 and s["d1_raw"] < 0.1 and s["f_px"] == 700


def test_score_survives_degenerate_disparity():
    for disp in (np.zeros((480, 640)), np.full((480, 640), 5.0), -np.ones((480, 640))):
        assert all(np.isfinite(v) for v in exp2_aging.score({"disp": disp}, gt_map()).values())


# ---------------------------------------------------------------- Exp 2: data, checkpoint, report

def test_select_images_is_a_seeded_spread_subset():
    idx = np.arange(0, 1308, 2)
    assert exp2_aging.select_images(idx, None, 0) == idx.tolist() == exp2_aging.select_images(idx, 654, 0)
    a = exp2_aging.select_images(idx, 20, 0)
    assert a == sorted(set(a)) and len(a) == 20 and set(a) <= set(idx.tolist())
    assert a != idx[:20].tolist() and max(a) > 654
    assert a == exp2_aging.select_images(idx, 20, 0) != exp2_aging.select_images(idx, 20, 1)
    with pytest.raises(exp2_aging.EvalInputError):
        exp2_aging.select_images(idx, 0, 0)


def write_nyu(folder, n=4):
    h5py = pytest.importorskip("h5py", reason="uv sync --group eval")
    savemat = pytest.importorskip("scipy.io", reason="uv sync --group eval").savemat
    img = np.random.default_rng(0).integers(0, 256, (n, 480, 640, 3), dtype=np.uint8)
    depth = np.stack([gt_map() + i for i in range(n)])
    folder.mkdir()
    with h5py.File(folder / "nyu_depth_v2_labeled.mat", "w") as f:  # MATLAB axis order, reversed by HDF5
        f["images"], f["depths"] = img.transpose(0, 3, 2, 1), depth.transpose(0, 2, 1)
    savemat(str(folder / "splits.mat"), {"testNdxs": np.array([[2], [4]])})  # MATLAB is 1-based
    return img, depth


def test_nyu_loader_axes_and_one_based_split(tmp_path):
    img, depth = write_nyu(tmp_path / "nyu")
    nyu = exp2_aging.NYUDepthV2(tmp_path / "nyu", "depths")
    assert nyu.test_idx.tolist() == [1, 3]
    got_img, got_depth = nyu[3]
    np.testing.assert_array_equal(got_img, img[3])
    np.testing.assert_array_equal(got_depth, depth[3])
    nyu.close()


def test_exp2_main_resumes_and_refuses_other_settings(tmp_path, monkeypatch, capsys):
    write_nyu(tmp_path / "nyu")
    calls = []

    class FakePro:
        def predict(self, img):
            calls.append(1)
            return {"depth": 2 * gt_map(), "f_px": 500.0}

    class FakeDav2:
        def predict(self, img):
            calls.append(1)
            return {"disp": 1 / gt_map()}
    monkeypatch.setattr(exp2_aging, "LOADERS", {"depthpro": FakePro, "depth_anything_v2": FakeDav2})
    out = tmp_path / "out"
    args = ["--data-dir", str(tmp_path / "nyu"), "--output", str(out), "--conditions", "clean", "blur"]
    assert exp2_aging.main(args) == 0
    assert len(calls) == 2 * 2 * 2
    for name in ("per_image.csv", "results.csv", "summary.md", "run_meta.json", "aging_samples.png"):
        assert (out / name).is_file()

    assert exp2_aging.main(args) == 0 and len(calls) == 8  # nothing left to do
    text = (out / "per_image.csv").read_bytes()
    (out / "per_image.csv").write_bytes(text[:-12])  # crash in the middle of the last line
    assert exp2_aging.main(args) == 0 and len(calls) == 9  # only that row again
    assert len(exp2_aging.read_rows(out / "per_image.csv")) == 8

    assert exp2_aging.main([*args, "--seed", "1"]) == 2
    assert "--overwrite" in capsys.readouterr().err
    assert exp2_aging.main([*args, "--seed", "1", "--overwrite"]) == 0 and len(calls) == 17


def test_exp2_missing_data_is_a_clean_error(tmp_path, capsys):
    pytest.importorskip("h5py")
    pytest.importorskip("scipy")
    assert exp2_aging.main(["--data-dir", str(tmp_path / "none"), "--output", str(tmp_path / "out")]) == 2
    assert "--download" in capsys.readouterr().err


def test_exp2_summary():
    def row(model, cond, aff, f=None):
        base = {**dict.fromkeys(exp2_aging.METRICS), "AbsRel_aff": aff, "d1_aff": 1.0, "AbsRel_med": aff, "d1_med": 1.0}
        if f:
            base.update(AbsRel_raw=aff, d1_raw=1.0, f_px=f)
        return {"model": model, "img_idx": 3, "condition": cond, **base}
    data = [row("depthpro", "clean", 0.1, 500.0), row("depthpro", "blur", 0.2, 550.0),
            row("depth_anything_v2", "clean", 0.1), row("depth_anything_v2", "blur", 0.15)]
    results = exp2_aging.summarize({exp2_aging.row_key(r): r for r in data}, list(exp2_aging.MODELS), [3],
                                   ["clean", "blur"])
    pro, dav2 = results[1], results[3]
    assert pro["AbsRel_aff_vs_clean_pct"] == pytest.approx(100) and pro["f_drift_pct"] == pytest.approx(10)
    assert dav2["AbsRel_aff_vs_clean_pct"] == pytest.approx(50) and dav2["f_drift_pct"] is None
    text = exp2_aging.build_summary(results, 1, 0, "depths")
    assert "## depthpro" in text and "## depth_anything_v2" in text and "+100.0%" in text
