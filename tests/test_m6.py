import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from src.common.config import load_config
from src.common.io import load_gray, load_rgb, save_gray, save_npy, save_rgb
from src import m6_camera as m6

K = np.array([[120.0, 0, 48.0], [0, 120.0, 32.0], [0, 0, 1]])


# ---------------------------------------------------------------- camera model

@pytest.mark.parametrize("path", m6.PATHS)
def test_poses_frame0_identity(path):
    poses = m6.camera_poses(path, 25, 5.0, 0.03, 0.035)
    assert poses.shape == (25, 4, 4)
    assert np.allclose(poses[0], np.eye(4))
    assert np.allclose(poses[:, 3], [0, 0, 0, 1])
    for P in poses:  # R is a rotation
        assert np.allclose(P[:3, :3] @ P[:3, :3].T, np.eye(3))


def test_single_frame_is_identity():
    for path in m6.PATHS:
        assert np.allclose(m6.camera_poses(path, 1, 5.0, 0.03, 0.035), np.eye(4)[None])


def test_dolly_in_smoothstep():
    d, n = 5.0, 25
    t = m6.camera_poses("dolly_in", n, d, 0.03, 0.035)[:, :3, 3]
    assert np.allclose(t[:, :2], 0)
    assert np.isclose(t[-1, 2], -0.03 * d)  # moving forward by A gives t_z = -A
    assert np.all(np.diff(t[:, 2]) <= 1e-12)
    assert np.isclose(t[n // 2, 2], -0.03 * d * 0.5)


def test_pan_lr():
    d, n = 4.0, 8
    t = m6.camera_poses("pan_lr", n, d, 0.03, 0.035)[:, :3, 3]
    assert np.allclose(t[:, 0], -0.03 * d * np.sin(2 * np.pi * np.arange(n) / n))
    assert np.allclose(t[:, 1:], 0)


def test_orbit_keeps_pivot_fixed():
    d = 3.0
    for P in m6.camera_poses("orbit_small", 10, d, 0.03, 0.035):
        pivot = np.array([0, 0, d])
        assert np.allclose(P[:3, :3] @ pivot + P[:3, 3], pivot)
    theta = 0.035 * np.sin(2 * np.pi * 2 / 10)
    assert np.allclose(m6.camera_poses("orbit_small", 10, d, 0.03, 0.035)[2, :3, :3], m6.rot_y(theta))


def test_unknown_path():
    with pytest.raises(ValueError):
        m6.camera_poses("spiral", 5, 1.0, 0.03, 0.035)


def test_output_intrinsics():
    K_out = m6.output_intrinsics(K, 1.08)
    assert np.isclose(K_out[0, 0], 120 * 1.08) and np.isclose(K_out[1, 1], 120 * 1.08)
    assert K_out[0, 2] == K[0, 2] and K_out[1, 2] == K[1, 2]


def test_reference_depth():
    depth = np.linspace(0.5, 30, 100, dtype=np.float32).reshape(10, 10)
    alpha = np.zeros((10, 10), np.uint8)
    alpha[2:4, 2:6] = 200
    assert np.isclose(m6.reference_depth(depth, alpha), np.median(depth[2:4, 2:6]))
    assert np.isclose(m6.reference_depth(depth, np.zeros_like(alpha)), np.clip(np.percentile(depth, 20), 1, 10))
    assert m6.reference_depth(np.full((4, 4), 50.0, np.float32), np.zeros((4, 4), np.uint8)) == 10.0
    assert m6.reference_depth(np.full((4, 4), 0.2, np.float32), np.zeros((4, 4), np.uint8)) == 1.0


@pytest.mark.parametrize("path", m6.PATHS)
def test_homography_matches_projection(path):
    """H_i maps the pixel of a point on the plane Z = d to K_out (R X + t)."""
    d = 4.0
    K_out = m6.output_intrinsics(K, 1.08)
    rng = np.random.default_rng(1)
    uv = rng.uniform([0, 0], [96, 64], (50, 2))
    X = d * (np.c_[uv, np.ones(50)] @ np.linalg.inv(K).T)
    for P in m6.camera_poses(path, 9, d, 0.03, 0.035):
        R, t = P[:3, :3], P[:3, 3]
        u, v, _ = m6.project(X, K_out, R, t)
        q = np.c_[uv, np.ones(50)] @ m6.plane_homography(K, K_out, R, t, d).T
        assert np.allclose(q[:, :2] / q[:, 2:], np.c_[u, v], atol=1e-9)


# ---------------------------------------------------------------- background mesh

def test_triangle_mask_drops_depth_breaks():
    z = np.ones((3, 3))
    z[:, 2] = 2.0  # jump between column 1 and 2
    keep = m6.triangle_mask(z, 1.15)
    assert keep[:, 0].all() and not keep[:, 1].any()


@pytest.mark.parametrize("path", m6.PATHS)
def test_mesh_of_a_plane_equals_the_homography(path):
    """A fronto-parallel background at depth d must render exactly like the person-plane homography."""
    d, h, w = 4.0, 64, 96
    K_out = m6.output_intrinsics(K, 1.08)
    mesh = m6.BackgroundMesh(np.full((h, w), d, np.float32), K, 2, 1.15)
    vv, uu = np.mgrid[0:h, 0:w].astype(np.float64)
    for P in m6.camera_poses(path, 9, d, 0.03, 0.035):
        R, t = P[:3, :3], P[:3, 3]
        map_x, map_y, holes = mesh.maps(K_out, R, t)
        Hinv = np.linalg.inv(m6.plane_homography(K, K_out, R, t, d))
        q = np.stack([uu, vv, np.ones_like(uu)], -1) @ Hinv.T
        ok = ~holes
        assert ok.mean() > 0.97  # only edge pixels not reached when the camera moves sideways
        assert np.abs(map_x[ok] - (q[..., 0] / q[..., 2])[ok]).max() < 1e-3
        assert np.abs(map_y[ok] - (q[..., 1] / q[..., 2])[ok]).max() < 1e-3


def test_zbuffer_keeps_nearest():
    """A near square in front of a far plane wins where they overlap."""
    h, w = 64, 96
    depth = np.full((h, w), 10.0, np.float32)
    depth[20:40, 30:60] = 2.0
    mesh = m6.BackgroundMesh(depth, K, 2, 1.15)
    map_x, map_y, holes = mesh.maps(K, np.eye(3), np.array([0.05, 0, 0]))
    # near square moves more (parallax) and still shows its own source pixels in its center
    assert 30 <= map_x[30, 50] < 60 and 20 <= map_y[30, 50] < 40
    assert holes.any()  # disocclusion next to the square


def test_composite_exact_under_full_alpha():
    rng = np.random.default_rng(0)
    person, bg = (rng.integers(0, 256, (8, 8, 3), dtype=np.uint8) for _ in range(2))
    alpha = np.full((8, 8), 255, np.uint8)
    alpha[0] = 0
    out = m6.composite(person, alpha, bg)
    assert np.array_equal(out[1:], person[1:]) and np.array_equal(out[0], bg[0])


def test_label_bottom_right_english_fallback():
    frame = np.full((200, 320, 3), 128, np.uint8)
    out = m6.add_label(frame, "部分畫面為 AI 生成", "")
    changed = np.argwhere(np.any(out != frame, axis=-1))
    assert len(changed) > 0
    assert changed[:, 0].min() >= 100 and changed[:, 1].min() >= 100  # only the bottom-right part
    assert np.array_equal(m6.add_label(frame, "x", "missing/font.ttf"), out)  # missing font -> same fallback


# ---------------------------------------------------------------- run() on a synthetic photo

def write_synthetic(photo_dir: Path, h=64, w=96, person=True) -> None:
    rng = np.random.default_rng(0)
    img = cv2.GaussianBlur(rng.integers(0, 256, (h, w, 3), dtype=np.uint8), (0, 0), 2)
    save_rgb(photo_dir / "restored.png", img)
    save_rgb(photo_dir / "bg_rgb.png", img)
    depth = np.full((h, w), 6.0, np.float32)
    alpha = np.zeros((h, w), np.uint8)
    if person:
        depth[16:56, 36:60] = 3.0
        alpha[16:56, 36:60] = 255
    save_npy(photo_dir / "depth.npy", depth)
    save_npy(photo_dir / "bg_depth.npy", np.maximum(depth, 6.0 * (alpha >= 128)))
    save_gray(photo_dir / "person_alpha.png", alpha)
    (photo_dir / "K.json").write_text(json.dumps({"fx": 120.0, "fy": 120.0, "cx": w / 2, "cy": h / 2,
                                                  "source": "fov"}), encoding="utf-8")


@pytest.fixture
def cfg():
    c = load_config()
    c["frames"], c["mode"] = 5, "25d"
    return c


@pytest.mark.parametrize("person", [True, False])
def test_run_writes_outputs(tmp_path, cfg, person):
    write_synthetic(tmp_path, person=person)
    m6.run(tmp_path, cfg)
    video = tmp_path / "out_25d.mp4"
    assert video.is_file() and video.stat().st_size > 0
    import imageio_ffmpeg
    reader = imageio_ffmpeg.read_frames(str(video))
    meta = next(reader)
    assert meta["size"] == (96, 64) and sum(1 for _ in reader) == 5
    poses = np.load(tmp_path / "poses.npy")
    assert poses.dtype == np.float32 and poses.shape == (5, 4, 4) and np.allclose(poses[0], np.eye(4))
    cam = json.loads((tmp_path / "camera.json").read_text(encoding="utf-8"))
    assert set(cam) == {"path", "frames", "fps", "max_translation_ratio", "max_angle_rad", "zoom_factor", "d_ref"}
    assert cam["d_ref"] == pytest.approx(3.0 if person else 6.0)
    runs = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))["runs"]
    assert runs[-1]["module"] == "m6"


def test_dynamic_uses_bg_frames_and_label(tmp_path, cfg):
    write_synthetic(tmp_path, person=False)
    for i in range(cfg["frames"]):
        save_rgb(tmp_path / "bg_frames" / f"{i:04d}.png", np.full((64, 96, 3), 40 * i, np.uint8))
    cfg["mode"], cfg["camera"]["path"] = "dynamic", "pan_lr"
    frames = m6.render_frames(tmp_path, cfg)
    assert np.all(frames[2] == 80)  # flat texture of frame 2
    m6.run(tmp_path, cfg)
    assert (tmp_path / "out_dynamic.mp4").is_file()
    assert not (tmp_path / "out_25d.mp4").exists()


# ---------------------------------------------------------------- spec section 7, criterion 3 on golden

GOLDEN = Path(__file__).resolve().parents[1] / "photos" / "golden"
GOLDEN_FILES = ["restored.png", "depth.npy", "K.json", "person_alpha.png", "bg_rgb.png", "bg_depth.npy"]


@pytest.mark.skipif(not all((GOLDEN / f).is_file() for f in GOLDEN_FILES),
                    reason="needs photos/golden/ with M1-M4 outputs")
@pytest.mark.parametrize("path", ["dolly_in", "pan_lr"])
def test_golden_person_region_unchanged(path):
    """Forward warp only: P_i = warp(restored, H_i), A_i = warp(alpha, H_i), core = (A_i >= 250) eroded."""
    cfg = load_config(GOLDEN / "config.yaml")
    cfg["mode"], cfg["camera"]["path"] = "25d", path
    alpha = load_gray(GOLDEN / "person_alpha.png")
    if not (alpha >= 128).any():
        pytest.skip("golden has no person")
    restored = load_rgb(GOLDEN / "restored.png")
    frames = m6.render_frames(GOLDEN, cfg)
    r = cfg["eval"]["core_erode_px"]
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    h, w = alpha.shape
    for i, H in enumerate(m6.person_homographies(GOLDEN, cfg)):
        P = cv2.warpPerspective(restored, H, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        A = cv2.warpPerspective(alpha, H, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                                borderValue=0)
        core = cv2.erode((A >= 250).astype(np.uint8), kernel).astype(bool)
        assert core.any()
        diff = np.abs(frames[i].astype(np.float32) - P.astype(np.float32))[core].mean()
        assert diff < cfg["eval"]["person_diff_threshold"], f"frame {i}: {diff:.3f}"
