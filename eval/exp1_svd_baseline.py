"""Exp 1(a), T-17: full-generative baseline. Stable Video Diffusion img2vid-xt on whole public photos.

This is the ONLY place in the project where a person's pixels enter a generative model (AGENTS.md
rule 1), and only for photos whose source.json passes the public-licence check. Output is for the
course report; it must not go into the USR entry (SVD is under the Stability AI Community License).

    CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=<id> \\
        uv run --group eval python -m eval.exp1_svd_baseline --photos golden
    ... python -m eval.exp1_svd_baseline --all

Writes outputs/eval/exp1a_svd/<id>.mp4 (same H, W as restored.png) and run_meta.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

import cv2
import numpy as np

from eval.common import (PHOTOS, SAMPLES, SVD_DIR, EvalInputError, add_photo_args, check_photo_m2_model, gpu_info,
                         now_iso, pkg_versions, release_gpu, resolve_photo_ids, validate_public_sample, write_json)
from run import InputError
from src.common.config import load_config
from src.common.io import load_rgb
from src.m6_camera import encode_mp4

SVD_MODEL_ID = "stabilityai/stable-video-diffusion-img2vid-xt"


def svd_size(w: int, h: int, max_w: int = 1024, max_h: int = 576) -> tuple[int, int]:
    """(width, height) for SVD: inside max_w x max_h, aspect kept up to rounding, multiples of 64.

    A portrait photo uses the box turned on its side (max_h x max_w), so it keeps its orientation.
    """
    if h > w:
        sh, sw = svd_size(h, w, max_w, max_h)
        return sw, sh
    scale = min(max_w / w, max_h / h)

    def snap(x: float, limit: int) -> int:
        return int(max(64, min(round(x / 64) * 64, limit // 64 * 64)))
    return snap(w * scale, max_w), snap(h * scale, max_h)


def memory_plan(free_gib: float) -> dict:
    """How to fit SVD-XT in the VRAM that is free right now (the lab server is shared)."""
    if free_gib >= 22:
        return {"cpu_offload": False, "forward_chunking": False, "decode_chunk_size": 8}
    if free_gib >= 14:
        return {"cpu_offload": True, "forward_chunking": False, "decode_chunk_size": 4}
    return {"cpu_offload": True, "forward_chunking": True, "decode_chunk_size": 2}


def load_pipeline(plan: dict):
    import torch
    from diffusers import StableVideoDiffusionPipeline

    pipe = StableVideoDiffusionPipeline.from_pretrained(SVD_MODEL_ID, torch_dtype=torch.float16, variant="fp16")
    if plan["cpu_offload"]:
        pipe.enable_model_cpu_offload()
    else:
        pipe.to("cuda")
    if plan["forward_chunking"]:
        pipe.unet.enable_forward_chunking()
    return pipe


def generate(pipe, img: np.ndarray, opts: dict, plan: dict) -> np.ndarray:
    """uint8 (N, H, W, 3) RGB frames at the size of img."""
    import torch
    from PIL import Image

    h, w = img.shape[:2]
    sw, sh = opts["svd_size"]
    small = Image.fromarray(cv2.resize(img, (sw, sh), interpolation=cv2.INTER_AREA))
    out = pipe(small, width=sw, height=sh, num_frames=opts["frames"], fps=opts["fps"],
               motion_bucket_id=opts["motion_bucket_id"], decode_chunk_size=plan["decode_chunk_size"],
               generator=torch.Generator("cpu").manual_seed(opts["seed"]))  # per photo: order does not matter
    return np.stack([cv2.resize(np.asarray(f.convert("RGB")), (w, h), interpolation=cv2.INTER_CUBIC)
                     for f in out.frames[0]])


def photo_options(cfg: dict, args, w: int, h: int) -> dict:
    """Effective settings: configs/default.yaml + samples/<id>/config.yaml, then CLI flags."""
    def pick(flag, default):
        return default if flag is None else flag
    max_side = int(pick(args.max_side, cfg["m5"]["svd_max_side"]))
    return {"seed": int(pick(args.seed, cfg["m5"]["seed"])),
            "motion_bucket_id": int(pick(args.motion_bucket_id, cfg["m5"]["svd_motion_bucket_id"])),
            "frames": int(pick(args.frames, cfg["frames"])), "fps": int(pick(args.fps, cfg["fps"])),
            "crf": int(pick(args.crf, cfg["m6"]["crf"])),
            "svd_size": list(svd_size(w, h, max_side, max_side * 9 // 16))}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_photo_args(p)
    p.add_argument("--seed", type=int, help="default: m5.seed")
    p.add_argument("--motion-bucket-id", type=int, help="default: m5.svd_motion_bucket_id")
    p.add_argument("--max-side", type=int, help="default: m5.svd_max_side (box is max_side x max_side*9/16)")
    p.add_argument("--frames", type=int, help="default: frames")
    p.add_argument("--fps", type=int, help="default: fps")
    p.add_argument("--crf", type=int, help="default: m6.crf")
    p.add_argument("--cpu-offload", action=argparse.BooleanOptionalAction, default=None,
                   help="default: from free VRAM")
    p.add_argument("--decode-chunk-size", type=int, help="default: from free VRAM")
    p.add_argument("--output", type=Path, default=SVD_DIR)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    jobs = {}
    try:  # check every photo before loading a 9 GB model
        for pid in resolve_photo_ids(args.photos, args.all):
            source = validate_public_sample(SAMPLES / pid)
            audit = check_photo_m2_model(SAMPLES / pid, PHOTOS / pid, args.allow_m2_mismatch)
            img = load_rgb(PHOTOS / pid / "restored.png")
            h, w = img.shape[:2]
            opts = photo_options(load_config(SAMPLES / pid / "config.yaml"), args, w, h)
            jobs[pid] = (img, {"license": source["license"], "m2": audit, **opts})
    except (InputError, EvalInputError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    import torch
    if not torch.cuda.is_available():
        print("error: SVD needs a CUDA GPU (lab server); none found", file=sys.stderr)
        return 2
    gpu = gpu_info()
    plan = memory_plan(gpu["free_vram_gib"])
    if args.cpu_offload is not None:
        plan["cpu_offload"] = args.cpu_offload
    if args.decode_chunk_size is not None:
        plan["decode_chunk_size"] = args.decode_chunk_size
    print(f"{gpu['gpu']}: {gpu['free_vram_gib']} / {gpu['total_vram_gib']} GiB free -> {plan}", flush=True)

    args.output.mkdir(parents=True, exist_ok=True)
    meta_path = args.output / "run_meta.json"
    done: dict = {}
    if meta_path.is_file():  # keep the entries of photos made by an earlier run
        done = json.loads(meta_path.read_text(encoding="utf-8")).get("photos", {})
    failed = []
    pipe = None
    try:
        pipe = load_pipeline(plan)
        for pid, (img, info) in jobs.items():
            t0 = time.time()
            torch.cuda.reset_peak_memory_stats()
            err = False
            try:
                frames = generate(pipe, img, info, plan)
                encode_mp4(args.output / f"{pid}.mp4", frames, info["fps"], info["crf"])
            except Exception:  # keep going; report at the end
                traceback.print_exc()
                failed.append(pid)
                err = True
            if err:
                release_gpu()  # outside except so the traceback no longer pins CUDA tensors
                continue
            done[pid] = {**info, **plan, **gpu, "seconds": round(time.time() - t0, 1),
                         "peak_vram_gib": round(torch.cuda.max_memory_allocated() / 2 ** 30, 2),
                         "timestamp": now_iso()}
            print(f"[{pid}] SVD {info['svd_size']} {done[pid]['seconds']} s, "
                  f"peak {done[pid]['peak_vram_gib']} GiB", flush=True)
            write_json(meta_path, {"model": SVD_MODEL_ID, "versions": pkg_versions("diffusers", "torch", "accelerate"),
                                   "photos": done})
    finally:
        pipe = None
        release_gpu()
    print(f"done: {len(jobs) - len(failed)}/{len(jobs)}" + (f"; failed: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
