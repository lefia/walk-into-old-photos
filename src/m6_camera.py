"""M6 Virtual camera + compositing (docs/spec.md 5, M6). Core CV part of the project.

Inputs (photos/<id>/): restored.png, depth.npy, K.json, person_alpha.png, bg_rgb.png, bg_depth.npy,
bg_frames/ (dynamic only). Outputs: out_<mode>.mp4, camera.json, poses.npy.

Conventions: OpenCV axes (+X right, +Y down, +Z forward); world = camera 0; frame i pose is
camera-from-world, X_i = R_i X_0 + t_i. Pixel (u, v) is the pixel center, the same convention as
cv2.warpPerspective / cv2.remap.

Hand-written geometry (NumPy): K_out, camera paths, back-projection, K_out[R|t] projection and the
plane homography H_i = K_out (R_i + t_i n^T / d) K^-1. numba is used only for the z-buffer
rasterization loop. OpenCV does resampling (remap, warpPerspective), hole filling and erosion.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import cv2
import numba
import numpy as np

from src.common.io import append_meta, load_gray, load_npy, load_rgb, save_npy

PATHS = ("dolly_in", "pan_lr", "orbit_small")
FALLBACK_LABEL = "Partly AI-generated"
HOLE_INPAINT_RADIUS = 3


# ---------------------------------------------------------------- camera model

def load_K(photo_dir: Path) -> np.ndarray:
    k = json.loads((Path(photo_dir) / "K.json").read_text(encoding="utf-8"))
    return np.array([[k["fx"], 0.0, k["cx"]], [0.0, k["fy"], k["cy"]], [0.0, 0.0, 1.0]])


def output_intrinsics(K: np.ndarray, zoom_factor: float) -> np.ndarray:
    """K_out: focal lengths x zoom_factor, same principal point."""
    K_out = np.array(K, dtype=np.float64, copy=True)
    K_out[0, 0] *= zoom_factor
    K_out[1, 1] *= zoom_factor
    return K_out


def reference_depth(depth: np.ndarray, person_alpha: np.ndarray) -> float:
    """d = median depth of the person (alpha >= 128); no person -> 20th percentile clipped to [1, 10] m."""
    person = person_alpha >= 128
    if person.any():
        return float(np.median(depth[person]))
    return float(np.clip(np.percentile(depth, 20), 1.0, 10.0))


def rot_y(theta: float) -> np.ndarray:
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def camera_poses(path: str, n: int, d: float, max_translation_ratio: float,
                 max_angle_rad: float) -> np.ndarray:
    """(n, 4, 4) camera-from-world poses [R_i | t_i]; frame 0 is the identity for every path."""
    if path not in PATHS:
        raise ValueError(f"unknown camera.path {path!r}; use one of {', '.join(PATHS)}")
    if n < 1:
        raise ValueError("frames must be >= 1")
    A = max_translation_ratio * d
    poses = np.tile(np.eye(4), (n, 1, 1))
    if n == 1:
        return poses
    for i in range(n):
        R, t = np.eye(3), np.zeros(3)
        if path == "dolly_in":
            u = i / (n - 1)
            s = 3 * u ** 2 - 2 * u ** 3  # smoothstep
            t = np.array([0.0, 0.0, -A * s])
        elif path == "pan_lr":
            t = np.array([-A * np.sin(2 * np.pi * i / n), 0.0, 0.0])
        else:  # orbit_small: rotate about a vertical axis through P = (0, 0, d)
            R = rot_y(max_angle_rad * np.sin(2 * np.pi * i / n))
            t = (np.eye(3) - R) @ np.array([0.0, 0.0, d])
        poses[i, :3, :3] = R
        poses[i, :3, 3] = t
    return poses


def plane_homography(K: np.ndarray, K_out: np.ndarray, R: np.ndarray, t: np.ndarray, d: float,
                     n: np.ndarray = np.array([0.0, 0.0, 1.0])) -> np.ndarray:
    """H = K_out (R + t n^T / d) K^-1 for the plane n^T X_0 = d (input pixel -> frame pixel)."""
    H = K_out @ (R + np.outer(t, n) / d) @ np.linalg.inv(K)
    return H / H[2, 2]


def backproject(depth: np.ndarray, K: np.ndarray, us: np.ndarray, vs: np.ndarray) -> np.ndarray:
    """3D points X_0 = depth(u, v) K^-1 [u, v, 1]^T on the grid us x vs. Returns (len(vs), len(us), 3)."""
    uu, vv = np.meshgrid(us.astype(np.float64), vs.astype(np.float64))
    z = depth[np.ix_(vs, us)].astype(np.float64)
    Kinv = np.linalg.inv(K)
    rays = np.stack([uu, vv, np.ones_like(uu)], axis=-1) @ Kinv.T
    return rays * z[..., None]


def project(X: np.ndarray, K_out: np.ndarray, R: np.ndarray, t: np.ndarray):
    """K_out [R | t] X. Returns pixel coords (u, v) and camera-space depth z, each shaped like X[..., 0]."""
    Xc = X @ R.T + t
    p = Xc @ K_out.T
    z = Xc[..., 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        return p[..., 0] / z, p[..., 1] / z, z


def grid_axis(size: int, stride: int) -> np.ndarray:
    """0, stride, 2*stride, ... and always the last pixel, so the mesh covers the whole image."""
    a = np.arange(0, size, stride)
    return a if a[-1] == size - 1 else np.append(a, size - 1)


# ---------------------------------------------------------------- z-buffer rasterizer (numba)

@numba.njit(cache=True)
def _raster_triangle(ax, ay, az, bx, by, bz, cx, cy, cz, sa, sb, sc,
                     zbuf, map_x, map_y):
    """One triangle. a*: screen x, y and inverse depth; s*: source pixel (u, v) as a 2-tuple."""
    h, w = zbuf.shape
    area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if abs(area) < 1e-12:
        return
    x0 = max(int(np.ceil(min(ax, bx, cx))), 0)
    x1 = min(int(np.floor(max(ax, bx, cx))), w - 1)
    y0 = max(int(np.ceil(min(ay, by, cy))), 0)
    y1 = min(int(np.floor(max(ay, by, cy))), h - 1)
    eps = -1e-6
    for py in range(y0, y1 + 1):
        for px in range(x0, x1 + 1):
            wa = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
            wb = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
            wc = 1.0 - wa - wb
            if wa < eps or wb < eps or wc < eps:
                continue
            iz = wa * az + wb * bz + wc * cz  # inverse depth is linear in screen space
            if iz <= zbuf[py, px]:
                continue
            zbuf[py, px] = iz
            # perspective-correct source coordinates
            la, lb, lc = wa * az / iz, wb * bz / iz, wc * cz / iz
            map_x[py, px] = la * sa[0] + lb * sb[0] + lc * sc[0]
            map_y[py, px] = la * sa[1] + lb * sb[1] + lc * sc[1]


@numba.njit(cache=True)
def rasterize_mesh(px, py, inv_z, src_u, src_v, keep, h, w):
    """Z-buffer render of a grid mesh (two triangles per cell).

    px, py, inv_z: (gh, gw) projected vertex coords and 1/z in frame i. src_u, src_v: (gh, gw) source
    pixel of each vertex. keep: (gh-1, gw-1, 2) which triangles to draw. Returns (map_x, map_y,
    covered): for every output pixel, the source pixel to sample, and whether any triangle hit it.
    """
    zbuf = np.zeros((h, w), np.float64)  # stores 1/z; 0 = empty (infinitely far)
    map_x = np.full((h, w), -1.0, np.float32)
    map_y = np.full((h, w), -1.0, np.float32)
    gh, gw = px.shape
    for r in range(gh - 1):
        for c in range(gw - 1):
            for k in range(2):
                if not keep[r, c, k]:
                    continue
                if k == 0:
                    i0, j0, i1, j1, i2, j2 = r, c, r, c + 1, r + 1, c
                else:
                    i0, j0, i1, j1, i2, j2 = r, c + 1, r + 1, c + 1, r + 1, c
                if inv_z[i0, j0] <= 0 or inv_z[i1, j1] <= 0 or inv_z[i2, j2] <= 0:
                    continue  # vertex behind the camera
                _raster_triangle(px[i0, j0], py[i0, j0], inv_z[i0, j0],
                                 px[i1, j1], py[i1, j1], inv_z[i1, j1],
                                 px[i2, j2], py[i2, j2], inv_z[i2, j2],
                                 (src_u[i0, j0], src_v[i0, j0]),
                                 (src_u[i1, j1], src_v[i1, j1]),
                                 (src_u[i2, j2], src_v[i2, j2]),
                                 zbuf, map_x, map_y)
    covered = zbuf > 0
    return map_x, map_y, covered


def triangle_mask(z: np.ndarray, depth_break_ratio: float) -> np.ndarray:
    """keep[r, c, k]: triangle k of grid cell (r, c) has max/min vertex depth <= depth_break_ratio."""
    a, b, c, d = z[:-1, :-1], z[:-1, 1:], z[1:, :-1], z[1:, 1:]
    t0 = np.maximum(np.maximum(a, b), c) / np.minimum(np.minimum(a, b), c)  # (r,c) (r,c+1) (r+1,c)
    t1 = np.maximum(np.maximum(b, d), c) / np.minimum(np.minimum(b, d), c)  # (r,c+1) (r+1,c+1) (r+1,c)
    return np.stack([t0 <= depth_break_ratio, t1 <= depth_break_ratio], axis=-1)


class BackgroundMesh:
    """Background as a triangle mesh: back-projected once, re-projected for every pose."""

    def __init__(self, bg_depth: np.ndarray, K: np.ndarray, stride: int, depth_break_ratio: float):
        self.h, self.w = bg_depth.shape
        us, vs = grid_axis(self.w, stride), grid_axis(self.h, stride)
        self.X = backproject(bg_depth, K, us, vs)
        self.src_u, self.src_v = (a.astype(np.float64) for a in np.meshgrid(us, vs))
        self.keep = triangle_mask(self.X[..., 2], depth_break_ratio)

    def maps(self, K_out: np.ndarray, R: np.ndarray, t: np.ndarray):
        """Per output pixel source coordinates (map_x, map_y) and the hole mask for pose (R, t)."""
        u, v, z = project(self.X, K_out, R, t)
        inv_z = np.where(z > 1e-9, 1.0 / np.where(z > 1e-9, z, 1.0), 0.0)
        u = np.where(inv_z > 0, u, 0.0)
        v = np.where(inv_z > 0, v, 0.0)
        map_x, map_y, covered = rasterize_mesh(u, v, inv_z, self.src_u, self.src_v, self.keep, self.h, self.w)
        return map_x, map_y, ~covered


def render_background(texture: np.ndarray, map_x: np.ndarray, map_y: np.ndarray,
                      holes: np.ndarray) -> np.ndarray:
    out = cv2.remap(texture, np.maximum(map_x, 0), np.maximum(map_y, 0), cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_REPLICATE)
    if holes.any():
        out = cv2.inpaint(out, holes.astype(np.uint8) * 255, HOLE_INPAINT_RADIUS, cv2.INPAINT_TELEA)
    return out


def warp_person(restored: np.ndarray, alpha: np.ndarray, H: np.ndarray):
    """Person layer and its alpha warped by H (bilinear). Same resampling the person-region test uses."""
    h, w = alpha.shape
    person = cv2.warpPerspective(restored, H, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    a = cv2.warpPerspective(alpha, H, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                            borderValue=0)
    return person, a


def composite(person: np.ndarray, alpha: np.ndarray, background: np.ndarray) -> np.ndarray:
    """frame = a person + (1 - a) background, a = alpha / 255. Exactly `person` where alpha == 255."""
    a = alpha.astype(np.float32)[..., None] / 255.0
    p = person.astype(np.float32)
    out = p + (1.0 - a) * (background.astype(np.float32) - p)
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- rendering

def _setup(photo_dir: Path, cfg: dict) -> dict:
    photo_dir = Path(photo_dir)
    cam = cfg["camera"]
    restored = load_rgb(photo_dir / "restored.png")
    depth = load_npy(photo_dir / "depth.npy")
    alpha = load_gray(photo_dir / "person_alpha.png")
    bg_depth = load_npy(photo_dir / "bg_depth.npy")
    h, w = restored.shape[:2]
    for name, arr in (("depth.npy", depth), ("person_alpha.png", alpha), ("bg_depth.npy", bg_depth)):
        if arr.shape[:2] != (h, w):
            raise ValueError(f"{name} shape {arr.shape[:2]} != restored.png {(h, w)}")
    K = load_K(photo_dir)
    K_out = output_intrinsics(K, cam["zoom_factor"])
    d = reference_depth(depth, alpha)
    poses = camera_poses(cam["path"], int(cfg["frames"]), d, cam["max_translation_ratio"], cam["max_angle_rad"])
    return {"restored": restored, "alpha": alpha, "bg_depth": bg_depth, "K": K, "K_out": K_out,
            "d": d, "poses": poses}


def person_homographies(photo_dir: Path, cfg: dict) -> np.ndarray:
    """H_i for every frame, (N, 3, 3). Used by M6 and by the person-region test."""
    s = _setup(photo_dir, cfg)
    return np.stack([plane_homography(s["K"], s["K_out"], P[:3, :3], P[:3, 3], s["d"]) for P in s["poses"]])


def _texture(photo_dir: Path, cfg: dict, i: int, bg_rgb: np.ndarray) -> np.ndarray:
    if cfg.get("mode") == "dynamic":
        return load_rgb(Path(photo_dir) / "bg_frames" / f"{i:04d}.png")
    return bg_rgb


def _render(photo_dir: Path, cfg: dict):
    s = _setup(photo_dir, cfg)
    bg_rgb = load_rgb(Path(photo_dir) / "bg_rgb.png")
    mesh = BackgroundMesh(s["bg_depth"], s["K"], int(cfg["m6"]["mesh_stride"]), cfg["m6"]["depth_break_ratio"])
    has_person = bool(s["alpha"].any())
    frames = np.empty((len(s["poses"]),) + s["restored"].shape, np.uint8)
    for i, P in enumerate(s["poses"]):
        R, t = P[:3, :3], P[:3, 3]
        map_x, map_y, holes = mesh.maps(s["K_out"], R, t)
        bg = render_background(_texture(photo_dir, cfg, i, bg_rgb), map_x, map_y, holes)
        if has_person:
            person, a = warp_person(s["restored"], s["alpha"], plane_homography(s["K"], s["K_out"], R, t, s["d"]))
            frames[i] = composite(person, a, bg)
        else:
            frames[i] = bg
    return frames, s


def render_frames(photo_dir: Path, cfg: dict) -> np.ndarray:
    """uint8 (N, H, W, 3) RGB pre-encode frames, without the label. Used by tests."""
    return _render(photo_dir, cfg)[0]


# ---------------------------------------------------------------- label + encoding

def add_label(frame: np.ndarray, text: str, font_path: str = "") -> np.ndarray:
    """Burn the AI label into the bottom-right corner (Pillow). No usable font -> English fallback."""
    from PIL import Image, ImageDraw, ImageFont

    h, w = frame.shape[:2]
    size = max(12, round(h / 28))
    if font_path and Path(font_path).is_file():
        font = ImageFont.truetype(str(font_path), size)
    else:
        font, text = ImageFont.load_default(size=size), FALLBACK_LABEL
    img = Image.fromarray(frame)
    draw = ImageDraw.Draw(img)
    stroke = max(1, size // 12)
    x0, y0, x1, y1 = draw.textbbox((0, 0), text, font=font, stroke_width=stroke)
    margin = max(8, size // 2)
    draw.text((w - margin - (x1 - x0) - x0, h - margin - (y1 - y0) - y0), text, font=font,
              fill=(255, 255, 255), stroke_width=stroke, stroke_fill=(0, 0, 0))
    return np.asarray(img, dtype=np.uint8)


def encode_mp4(path: Path, frames: np.ndarray, fps: float, crf: int) -> None:
    """H.264, yuv420p. H and W are multiples of 8 (M1), so no resize (macro_block_size=1)."""
    import imageio_ffmpeg

    n, h, w = frames.shape[:3]
    path = Path(path)
    tmp = path.with_name(path.stem + ".tmp.mp4")
    writer = imageio_ffmpeg.write_frames(str(tmp), (w, h), fps=fps, codec="libx264", pix_fmt_in="rgb24",
                                         pix_fmt_out="yuv420p", macro_block_size=1,
                                         output_params=["-crf", str(int(crf))], ffmpeg_log_level="error")
    writer.send(None)
    try:
        for f in frames:
            writer.send(np.ascontiguousarray(f).tobytes())
    finally:
        writer.close()
    tmp.replace(path)


def run(photo_dir: Path, cfg: dict) -> None:
    t0 = time.time()
    photo_dir = Path(photo_dir)
    mode = cfg.get("mode", "25d")
    frames, s = _render(photo_dir, cfg)
    if mode == "dynamic":
        frames = np.stack([add_label(f, cfg["m6"]["label_text"], cfg["m6"].get("label_font", "")) for f in frames])
    cam = cfg["camera"]
    save_npy(photo_dir / "poses.npy", s["poses"])
    (photo_dir / "camera.json").write_text(json.dumps({
        "path": cam["path"], "frames": int(cfg["frames"]), "fps": cfg["fps"],
        "max_translation_ratio": cam["max_translation_ratio"], "max_angle_rad": cam["max_angle_rad"],
        "zoom_factor": cam["zoom_factor"], "d_ref": s["d"]}, indent=2), encoding="utf-8")
    encode_mp4(photo_dir / f"out_{mode}.mp4", frames, cfg["fps"], cfg["m6"]["crf"])
    append_meta(photo_dir, "m6", "numpy-homography+numba-zbuffer",
                f"numpy {np.__version__}, numba {numba.__version__}, opencv {cv2.__version__}", None,
                time.time() - t0)
